import multiprocessing
import os
import sys
import time
import tempfile

# Add src to sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'src')))

from common.logger import setup_logging, get_logger, log_listener_process
from common.database import Database
from core.hasher import run_hasher

def test_hasher():
    # Setup logging
    log_queue = setup_logging()
    logger = get_logger("TestHasher")
    
    # Start the log listener process
    listener = multiprocessing.Process(target=log_listener_process, args=(log_queue,))
    listener.daemon = True
    listener.start()
    
    db_path = os.path.join(os.path.dirname(__file__), "test_hasher.db")
    if os.path.exists(db_path):
        os.remove(db_path)
    
    db = Database(db_path)
    
    # Create a dummy file to hash
    with tempfile.NamedTemporaryFile(delete=False, suffix=".mkv") as tmp:
        tmp_path = tmp.name
        # Write some data to make it real (at least 10MB to trigger chunked hashing logic in adba)
        # 10 * 1024 * 1024 = 10485760
        tmp.write(b"0" * (10485760))
    
    try:
        # Add to DB
        db.add_file(tmp_path)
        file_record = db.get_file_by_path(tmp_path)
        
        logger.info(f"Created test file {tmp_path}")
        
        # Start a worker process to hash the file
        p = multiprocessing.Process(
            target=run_hasher, 
            args=(db_path, log_queue, file_record['id'], tmp_path)
        )
        p.start()
        p.join()
        
        # Verify the result in DB
        updated_record = db.get_file_by_path(tmp_path)
        if updated_record and updated_record['status'] == 'HASHED' and updated_record['ed2k']:
            logger.info(f"SUCCESS: File hashed. ED2K: {updated_record['ed2k']}")
        else:
            logger.error(f"FAILURE: Hash status is {updated_record.get('status') if updated_record else 'NOT FOUND'}")
            
    finally:
        # Cleanup
        if os.path.exists(tmp_path):
            os.remove(tmp_path)
        
        # Allow time for logs to flush
        time.sleep(1)
        
        # Stop the listener
        log_queue.put(None)
        listener.join()
        
        # Close database connections if possible, then remove
        if os.path.exists(db_path):
            try:
                os.remove(db_path)
            except Exception as e:
                print(f"Cleanup warning: {e}")

if __name__ == "__main__":
    test_hasher()
