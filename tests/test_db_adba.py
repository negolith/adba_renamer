import sys
import os
import time

# Add src and src/adba to sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'src')))
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'src', 'adba')))

import adba
from common.database import Database
from common.logger import get_logger, setup_logging
import multiprocessing

def test_db_adba():
    # Setup logging
    log_queue = setup_logging()
    logger = get_logger("TestDB")
    
    db_path = os.path.join(os.path.dirname(__file__), "test_adba.db")
    if os.path.exists(db_path):
        os.remove(db_path)
    
    db = Database(db_path)
    
    # Simulate adding a file
    test_file = "test_anime.mkv"
    db.add_file(test_file, 1024*1024*100)
    
    file_record = db.get_file_by_path(test_file)
    logger.info(f"Added file: {file_record}")
    
    # Update with some fake adba data
    db.update_status(file_record['id'], "MATCHED", 
                     ed2k="1234567890abcdef1234567890abcdef",
                     aid=123,
                     fid=456,
                     gid=789,
                     eid=1011,
                     romaji_name="Test Anime",
                     epno="01",
                     ep_name="The Beginning",
                     group_short_name="TG",
                     group_name="TestGroup",
                     state=1,
                     crc32="abcdef12",
                     type="TV Series",
                     anime_total_episodes=24,
                     highest_episode_number=24,
                     anidb_file_name="Test_Anime_01.mkv",
                     file_type_extension="mkv")
    
    updated_record = db.get_file_by_path(test_file)
    logger.info(f"Updated file: {updated_record}")
    
    # Test getting pending files
    pending = db.get_pending_files("MATCHED")
    logger.info(f"Matched files: {len(pending)}")
    
    # Try to import adba and check it
    try:
        logger.info(f"ADBA version: {adba.__file__}")
        # We won't actually connect to AniDB here as we don't have credentials
        # but we check if we can instantiate a Connection
        conn = adba.Connection(user="test", password="test", keepAlive=False)
        logger.info("Successfully created ADBA Connection object (not connected)")
    except Exception as e:
        logger.error(f"ADBA instantiation failed: {e}")

    # Cleanup
    if os.path.exists(db_path):
        os.remove(db_path)

if __name__ == "__main__":
    test_db_adba()
