import os
import sys
# Add src to sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'src')))

import multiprocessing
import time
import tempfile
import shutil
from common.logger import setup_logging, get_logger, log_listener_process
from common.database import Database
from common.config import Config, DEFAULT_CONFIG
from core.renamer import RenamerWorker

def test_dynamic_template_reload():
    # Setup logging
    log_queue = setup_logging()
    logger = get_logger("TestDynamicTemplate")
    
    # Start the log listener process
    listener = multiprocessing.Process(target=log_listener_process, args=(log_queue,))
    listener.daemon = True
    listener.start()
    
    db_path = os.path.join(os.path.dirname(__file__), "test_dynamic.db")
    config_path = os.path.join(os.path.dirname(__file__), "test_config_dynamic.yaml")
    
    if os.path.exists(db_path): os.remove(db_path)
    if os.path.exists(config_path): os.remove(config_path)
    
    # Setup test folders
    temp_dir = tempfile.mkdtemp(prefix="dynamic_")
    src_folder = os.path.join(temp_dir, "src")
    out_folder = os.path.join(temp_dir, "out")
    os.makedirs(src_folder)
    os.makedirs(out_folder)
    
    # Create two test files
    file1 = os.path.join(src_folder, "file1.mkv")
    file2 = os.path.join(src_folder, "file2.mkv")
    for f_path in [file1, file2]:
        with open(f_path, "w") as f:
            f.write("content")

    db = Database(db_path)
    db.add_file(file1)
    db.add_file(file2)
    
    # Initialize config with default template
    config = Config(config_path)
    # Ensure it's explicitly set in the file
    config.set("renaming.template", DEFAULT_CONFIG["renaming"]["template"])
    
    metadata = {
        'group_short_name': 'GRP',
        'romaji_name': 'Anime',
        'crc32': 'ABC12345',
        'epno': '1',
        'file_type_extension': 'mkv',
        'ed2k': 'hash' # dummy for this test as we don't call _safe_move with actual hashing if we mock it or skip it
    }
    db.update_status(1, "MATCHED", **metadata)
    metadata['epno'] = '2'
    db.update_status(2, "MATCHED", **metadata)
    
    try:
        # Instantiate RenamerWorker ONCE
        # We need to bypass _safe_move's real hashing for speed/simplicity in this specific test
        # or just let it fail at move but check the template generation
        worker = RenamerWorker(db_path, out_folder, config_path=config_path, log_queue=log_queue)
        
        # 1. Process first file with default template
        # Default: {romaji_name} - {epno} [{group_short_name}][{crc32}].{file_type_extension}
        # Result: Anime - 01 [GRP][ABC12345].mkv
        file1_data = db.get_file_by_path(file1)
        
        # Mock _safe_move to always return True to avoid real hashing issues in this test
        worker._safe_move = lambda src, dst, hash: True
        
        worker.process_file(1, file1_data)
        
        updated1 = db.get_file_by_path(file1)
        res1 = os.path.basename(updated1['target_path'])
        expected1 = "Anime - 01 [GRP][ABC12345].mkv"
        
        if res1 == expected1:
            logger.info(f"SUCCESS: First file used default template: {res1}")
        else:
            logger.error(f"FAILURE: First file used wrong template: {res1}")

        # 2. Change template in config file
        new_template = "[{group_short_name}] {romaji_name} - {epno}.{file_type_extension}"
        config.set("renaming.template", new_template)
        logger.info(f"Changed template to: {new_template}")
        
        # 3. Process second file with SAME worker instance
        # Expected result: [GRP] Anime - 02.mkv
        file2_data = db.get_file_by_path(file2)
        worker.process_file(2, file2_data)
        
        updated2 = db.get_file_by_path(file2)
        res2 = os.path.basename(updated2['target_path'])
        expected2 = "[GRP] Anime - 02.mkv"
        
        if res2 == expected2:
            logger.info(f"SUCCESS: Second file used NEW template: {res2}")
        else:
            logger.error(f"FAILURE: Second file used wrong template: {res2}")

    finally:
        shutil.rmtree(temp_dir)
        log_queue.put(None)
        listener.join()
        if os.path.exists(db_path): os.remove(db_path)
        if os.path.exists(config_path): os.remove(config_path)

if __name__ == "__main__":
    # Add src to sys.path for the imports to work when running directly
    sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'src')))
    test_dynamic_template_reload()
