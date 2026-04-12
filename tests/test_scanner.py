import multiprocessing
import os
import sys
import time
import tempfile
import shutil

# Add src to sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'src')))

from common.logger import setup_logging, get_logger, log_listener_process
from common.database import Database
from core.scanner import run_scanner

def test_scanner():
    # Setup logging
    log_queue = setup_logging()
    logger = get_logger("TestScanner")
    
    # Start the log listener process
    listener = multiprocessing.Process(target=log_listener_process, args=(log_queue,))
    listener.daemon = True
    listener.start()
    
    db_path = os.path.join(os.path.dirname(__file__), "test_scanner.db")
    if os.path.exists(db_path):
        os.remove(db_path)
    
    # Setup watch folder
    watch_folder = tempfile.mkdtemp(prefix="watch_")
    logger.info(f"Using watch folder: {watch_folder}")
    
    # Create an initial file for the initial scan
    initial_file = os.path.join(watch_folder, "initial.mkv")
    with open(initial_file, "w") as f:
        f.write("initial file")
    
    try:
        # Start the scanner in a separate process
        scanner_process = multiprocessing.Process(
            target=run_scanner, 
            args=(db_path, [watch_folder], log_queue)
        )
        scanner_process.daemon = True
        scanner_process.start()
        
        # Wait for initial scan to complete
        time.sleep(2)
        
        # Check DB for initial file
        db = Database(db_path)
        record = db.get_file_by_path(initial_file)
        if record:
            logger.info(f"SUCCESS: Initial file {initial_file} found in DB")
        else:
            logger.error(f"FAILURE: Initial file {initial_file} not found in DB")
            
        # Create a new file while scanner is running
        new_file = os.path.join(watch_folder, "new_file.mp4")
        with open(new_file, "w") as f:
            f.write("new file content")
        
        # Wait for watchdog to detect
        time.sleep(2)
        
        record = db.get_file_by_path(new_file)
        if record:
            logger.info(f"SUCCESS: New file {new_file} found in DB via watchdog")
        else:
            logger.error(f"FAILURE: New file {new_file} not found in DB")
            
    finally:
        # Cleanup
        scanner_process.terminate()
        scanner_process.join()
        
        shutil.rmtree(watch_folder)
        
        # Stop the listener
        log_queue.put(None)
        listener.join()
        
        if os.path.exists(db_path):
            try:
                os.remove(db_path)
            except Exception as e:
                print(f"Cleanup warning: {e}")

if __name__ == "__main__":
    test_scanner()
