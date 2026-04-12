import logging
import os
import sys
from typing import Optional

# Add adba to sys.path to ensure we can import it correctly
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'adba')))

from adba import aniDBfileInfo as fileInfo
from common.database import Database
from common.logger import get_logger, worker_configurer

class HasherWorker:
    """
    A worker that calculates ED2K hashes using the adba library.
    It manages its own database connection and ensures that adba's internal 
    pickle-based caching doesn't cause race conditions.
    """
    
    def __init__(self, db_path: str, log_queue=None):
        if log_queue:
            worker_configurer(log_queue)
        
        self.logger = get_logger("HasherWorker")
        self.db = Database(db_path)
        # Point adba's cache to a unique location for this process to prevent race conditions.
        # adba's get_ED2K uses a global attribute on the function to store the cache,
        # which can lead to PermissionErrors when multiple processes try to write to the same pickle file.
        import uuid
        self.cache_loc = os.path.join(os.path.dirname(db_path), f".adba_hasher_{uuid.uuid4().hex}.tmp")

    def process_file(self, file_id: int, file_path: str) -> bool:
        """
        Calculates the hash for a single file and updates the database.
        """
        if not os.path.exists(file_path):
            self.logger.error(f"File not found: {file_path}")
            self.db.update_status(file_id, "ERROR", error_message="File not found")
            return False

        try:
            self.logger.info(f"Starting hashing for: {file_path}")
            self.db.update_status(file_id, "HASHING")
            
            # Using adba's get_ED2K. 
            # We use a temporary cache location for the worker to avoid squashing 
            # the main adba cache if it's being used elsewhere. 
            # forceHash=True ensures we actually compute it if the file is new to us.
            ed2k_hash = fileInfo.get_ED2K(file_path, forceHash=True, cacheLocation=self.cache_loc)
            file_size = os.path.getsize(file_path)
            
            if ed2k_hash:
                self.logger.info(f"Hash complete: {ed2k_hash} for {file_path}")
                self.db.update_status(file_id, "HASHED", ed2k=ed2k_hash, file_size=file_size)
                # Cleanup temp cache if it was created
                if os.path.exists(self.cache_loc):
                    try:
                        os.remove(self.cache_loc)
                    except:
                        pass
                return True
            else:
                self.logger.error(f"Failed to generate hash for: {file_path}")
                self.db.update_status(file_id, "ERROR", error_message="Hash generation failed")
                return False
                
        except Exception as e:
            self.logger.exception(f"Unexpected error hashing {file_path}: {e}")
            self.db.update_status(file_id, "ERROR", error_message=str(e))
            return False

def run_hasher(db_path: str, log_queue, file_id: int, file_path: str):
    """Entry point for multiprocessing."""
    worker = HasherWorker(db_path, log_queue)
    return worker.process_file(file_id, file_path)
