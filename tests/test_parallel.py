import multiprocessing
import os
import sys
import time
import tempfile
import uuid

# Add src to sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'src')))

from common.logger import setup_logging, get_logger, log_listener_process
from common.database import Database
from core.hasher import run_hasher
from core.renamer import run_renamer

def test_parallel_hashing():
    # Setup logging
    log_queue = setup_logging()
    logger = get_logger("TestParallel")
    
    # Start the log listener process
    listener = multiprocessing.Process(target=log_listener_process, args=(log_queue,))
    listener.daemon = True
    listener.start()
    
    db_path = os.path.join(os.path.dirname(__file__), "test_parallel.db")
    if os.path.exists(db_path):
        os.remove(db_path)
    
    db = Database(db_path)
    output_dir = os.path.join(os.path.dirname(__file__), "test_parallel_output")
    if not os.path.exists(output_dir):
        os.makedirs(output_dir)

    # Create two dummy files
    files = []
    for i in range(2):
        with tempfile.NamedTemporaryFile(delete=False, suffix=f"_{i}.mkv") as tmp:
            tmp_path = tmp.name
            # Write some data
            tmp.write(b"0" * (1024 * 1024)) # 1MB
            files.append(tmp_path)
            db.add_file(tmp_path)

    try:
        # File 1: for initial hash (HasherWorker)
        f1_record = db.get_file_by_path(files[0])
        # File 2: for verification hash (RenamerWorker)
        # We need to manually set it up as if it was already processed by Hasher and Processor
        f2_record = db.get_file_by_path(files[1])
        # Manually calculate a real hash for f2 so renamer can verify it
        import sys
        sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'src', 'adba')))
        from adba import aniDBfileInfo as fileInfo
        f2_hash = fileInfo.get_ED2K(files[1], forceHash=True)
        
        db.update_status(f2_record['id'], "HASHED", 
            ed2k=f2_hash, 
            file_size=os.path.getsize(files[1]),
            romaji_name='TestAnime',
            epno='01',
            group_short_name='TestGroup',
            crc32='ABCDEF12',
            file_type_extension='mkv'
        )
        f2_data = dict(db.get_file_by_path(files[1]))

        logger.info("Starting parallel workers...")
        
        # Worker 1: Hasher for File 1
        p1 = multiprocessing.Process(
            target=run_hasher, 
            args=(db_path, log_queue, f1_record['id'], files[0])
        )
        
        # Worker 2: Renamer for File 2
        p2 = multiprocessing.Process(
            target=run_renamer,
            args=(db_path, output_dir, None, log_queue, f2_record['id'], f2_data)
        )
        
        p1.start()
        p2.start()
        
        p1.join()
        p2.join()
        
        # Verify results
        f1_updated = db.get_file_by_path(files[0])
        f2_updated = db.get_file_by_path(files[1])
        
        if f1_updated['status'] == 'HASHED' and f1_updated['ed2k']:
            logger.info("HasherWorker SUCCESS")
        else:
            logger.error(f"HasherWorker FAILURE: status={f1_updated['status']}")

        if f2_updated['status'] == 'COMPLETED':
            logger.info("RenamerWorker SUCCESS")
        else:
            logger.error(f"RenamerWorker FAILURE: status={f2_updated['status']}")
            
    finally:
        # Cleanup
        for f in files:
            if os.path.exists(f):
                os.remove(f)
        
        import shutil
        if os.path.exists(output_dir):
            shutil.rmtree(output_dir, ignore_errors=True)
            
        # Allow time for logs to flush
        time.sleep(1)
        
        # Stop the listener
        log_queue.put(None)
        listener.join()
        
        # Close database connections
        if os.path.exists(db_path):
            try:
                os.remove(db_path)
            except Exception as e:
                print(f"Cleanup warning (DB): {e}")

if __name__ == "__main__":
    test_parallel_hashing()
