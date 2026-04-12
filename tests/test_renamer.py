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
from common.config import Config
from core.renamer import run_renamer

def test_renamer_custom_template():
    # Setup logging
    log_queue = setup_logging()
    logger = get_logger("TestRenamerCustom")
    
    # Start the log listener process
    listener = multiprocessing.Process(target=log_listener_process, args=(log_queue,))
    listener.daemon = True
    listener.start()
    
    db_path = os.path.join(os.path.dirname(__file__), "test_renamer_custom.db")
    config_path = os.path.join(os.path.dirname(__file__), "test_config_renamer.yaml")
    if os.path.exists(db_path):
        os.remove(db_path)
    if os.path.exists(config_path):
        os.remove(config_path)
    
    # Setup test paths
    temp_dir = tempfile.mkdtemp(prefix="renamer_custom_")
    src_folder = os.path.join(temp_dir, "src")
    out_folder = os.path.join(temp_dir, "out")
    os.makedirs(src_folder)
    os.makedirs(out_folder)
    
    src_file = os.path.join(src_folder, "old_name.mkv")
    with open(src_file, "w") as f:
        f.write("test content custom")
    
    # Calculate real hash
    sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'src', 'adba')))
    from adba import aniDBfileInfo as fileInfo
    real_ed2k = fileInfo.get_ED2K(src_file, forceHash=True)
    
    db = Database(db_path)
    db.add_file(src_file)
    
    # Custom template in config
    config = Config(config_path)
    custom_template = "[{group_short_name}] {romaji_name} - {epno} [{crc32}].{file_type_extension}"
    config.set("renaming.template", custom_template)
    
    # Fake metadata
    file_id = 1
    metadata = {
        'group_short_name': 'Wasurenai',
        'romaji_name': 'Yume-iro Patissiere',
        'crc32': '859f464d',
        'epno': '2',
        'file_type_extension': 'mkv',
        'ed2k': real_ed2k
    }
    db.update_status(file_id, "MATCHED", **metadata)
    
    try:
        file_data = db.get_file_by_path(src_file)
        
        # Pass the config_path instead of the template directly
        p = multiprocessing.Process(
            target=run_renamer, 
            args=(db_path, out_folder, config_path, log_queue, file_id, file_data)
        )
        p.start()
        p.join()
        
        updated_record = db.get_file_by_path(src_file)
        target_path = updated_record.get('target_path')
        
        if updated_record.get('status') == 'COMPLETED' and target_path:
            # Expected with custom template: [Wasurenai] Yume-iro Patissiere - 02 [859F464D].mkv
            expected_name = "[Wasurenai] Yume-iro Patissiere - 02 [859F464D].mkv"
            expected_path = os.path.join(out_folder, "Yume-iro Patissiere", expected_name)
            
            if os.path.exists(expected_path) and target_path == expected_path:
                logger.info(f"SUCCESS: Custom template worked: {target_path}")
            else:
                logger.error(f"FAILURE: Custom template failed. Got {target_path}, expected {expected_path}")
        else:
            logger.error(f"FAILURE: Status is {updated_record.get('status')}, error: {updated_record.get('error_message')}")

    finally:
        shutil.rmtree(temp_dir)
        log_queue.put(None)
        listener.join()
        if os.path.exists(db_path): os.remove(db_path)
        if os.path.exists(config_path): os.remove(config_path)

def test_renamer():
    # Setup logging
    log_queue = setup_logging()
    logger = get_logger("TestRenamer")
    
    # Start the log listener process
    listener = multiprocessing.Process(target=log_listener_process, args=(log_queue,))
    listener.daemon = True
    listener.start()
    
    db_path = os.path.join(os.path.dirname(__file__), "test_renamer.db")
    if os.path.exists(db_path):
        os.remove(db_path)
    
    # Setup test paths
    temp_dir = tempfile.mkdtemp(prefix="renamer_")
    src_folder = os.path.join(temp_dir, "src")
    out_folder = os.path.join(temp_dir, "out")
    os.makedirs(src_folder)
    os.makedirs(out_folder)
    
    src_file = os.path.join(src_folder, "old_name.mkv")
    with open(src_file, "w") as f:
        f.write("test content")
    
    # Calculate real hash for "test content"
    import sys
    sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'src', 'adba')))
    from adba import aniDBfileInfo as fileInfo
    real_ed2k = fileInfo.get_ED2K(src_file, forceHash=True)
    
    db = Database(db_path)
    db.add_file(src_file)
    
    # Fake metadata in DB using realistic adba CLI output
    file_id = 1
    metadata = {
        'group_short_name': 'Wasurenai',
        'romaji_name': 'Yume-iro Patissiere',
        'crc32': '859f464d',
        'ep_name': 'Legendary Sweets Spirits?',
        'epno': '2v3',
        'file_type_extension': 'mkv',
        'ed2k': real_ed2k
    }
    db.update_status(file_id, "MATCHED", **metadata)
    
    try:
        # Get data from DB
        file_data = db.get_file_by_path(src_file)
        
        # Use default config file (which doesn't exist yet, so it uses defaults)
        test_config_default = os.path.join(os.path.dirname(__file__), "test_config_renamer_default.yaml")
        p = multiprocessing.Process(
            target=run_renamer, 
            args=(db_path, out_folder, test_config_default, log_queue, file_id, file_data)
        )
        p.start()
        p.join()
        
        # Verify
        updated_record = db.get_file_by_path(src_file)
        target_path = updated_record.get('target_path')
        
        if updated_record.get('status') == 'COMPLETED' and target_path:
            # Expected: Yume-iro Patissiere - 02v3 [Wasurenai][859F464D].mkv
            # Note: epno 2v3 became "02v3", crc32 became "859F464D" (upper)
            expected_name = "Yume-iro Patissiere - 02v3 [Wasurenai][859F464D].mkv"
            expected_path = os.path.join(out_folder, "Yume-iro Patissiere", expected_name)
            
            if os.path.exists(expected_path) and target_path == expected_path:
                logger.info(f"SUCCESS: File renamed and moved to {target_path}")
                # Verify source is gone (it should be since it's a move)
                if not os.path.exists(src_file):
                    logger.info("SUCCESS: Source file deleted")
                else:
                    logger.error("FAILURE: Source file still exists")
            else:
                logger.error(f"FAILURE: File not at expected path. Got {target_path}, expected {expected_path}")
        else:
            logger.error(f"FAILURE: Status is {updated_record.get('status')}, error: {updated_record.get('error_message')}")

    except Exception as e:
        logger.exception(f"Test crashed: {e}")
            
    finally:
        # Cleanup
        shutil.rmtree(temp_dir)
        
        # Stop the listener
        log_queue.put(None)
        listener.join()
        
        if os.path.exists(db_path):
            try:
                os.remove(db_path)
            except Exception as e:
                print(f"Cleanup warning: {e}")
        
        if os.path.exists(os.path.join(os.path.dirname(__file__), "test_config_renamer_default.yaml")):
            os.remove(os.path.join(os.path.dirname(__file__), "test_config_renamer_default.yaml"))

if __name__ == "__main__":
    test_renamer_custom_template()
    test_renamer()
