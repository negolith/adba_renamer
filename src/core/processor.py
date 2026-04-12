import os
import sys
import logging
from typing import Optional, Dict, Any

# Add adba to sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'adba')))

import adba
from common.database import Database
from common.logger import get_logger, worker_configurer

class ProcessorWorker:
    """
    Worker that uses hashes to fetch metadata from AniDB via adba.
    """
    def __init__(self, db_path: str, username: str = None, password: str = None, log_queue=None):
        if log_queue:
            worker_configurer(log_queue)
        
        self.logger = get_logger("Processor")
        self.db = Database(db_path)
        self.username = username
        self.password = password
        self._connection = None

    @property
    def connection(self):
        if self._connection is None:
            if not self.username or not self.password:
                self.logger.error("No AniDB credentials provided, cannot connect")
                return None
            try:
                self.logger.info("Connecting to AniDB...")
                # We use commandDelay=2.1 as standard for non-donators to be safe
                self._connection = adba.Connection(user=self.username, password=self.password, commandDelay=2.1)
                self.logger.info("Connected to AniDB")
            except Exception as e:
                self.logger.error(f"Failed to connect to AniDB: {e}")
        return self._connection

    def process_file(self, file_id: int, file_path: str, ed2k: str, file_size: int) -> bool:
        """
        Fetches metadata for a file using its hash and size.
        """
        conn = self.connection
        if not conn:
            return False

        try:
            self.logger.info(f"Fetching metadata for {file_path} (ed2k: {ed2k})")
            
            # Use adba.Episode to get metadata (FileResponse)
            # We want specific fields. The Database schema has these columns.
            ep = adba.Episode(conn, filePath=file_path, calculate=False)
            ep.ed2k = ed2k
            ep.size = file_size
            
            # adba.Episode.load_data() calls conn.file()
            ep.load_data()
            
            if ep.fid:
                self.logger.info(f"Found match: {ep.romaji_name} - {ep.epno}")
                
                # Extract all relevant fields from the ep object
                # adba maps response fields to attributes
                metadata = {
                    'aid': getattr(ep, 'aid', None),
                    'fid': getattr(ep, 'fid', None),
                    'gid': getattr(ep, 'gid', None),
                    'eid': getattr(ep, 'eid', None),
                    'crc32': getattr(ep, 'crc32', None),
                    'group_short_name': getattr(ep, 'group_short_name', None),
                    'group_name': getattr(ep, 'group_name', None),
                    'state': getattr(ep, 'state', None),
                    'romaji_name': getattr(ep, 'romaji_name', None),
                    'type': getattr(ep, 'type', None),
                    'anime_total_episodes': getattr(ep, 'anime_total_episodes', None),
                    'highest_episode_number': getattr(ep, 'highest_episode_number', None),
                    'epno': getattr(ep, 'epno', None),
                    'ep_name': getattr(ep, 'ep_name', None),
                    'anidb_file_name': getattr(ep, 'anidb_file_name', None),
                    'file_type_extension': getattr(ep, 'file_type_extension', None)
                }
                
                self.db.update_status(file_id, "MATCHED", **metadata)
                return True
            else:
                self.logger.warning(f"No match found in AniDB for {file_path}")
                self.db.update_status(file_id, "ERROR", error_message="No match found in AniDB")
                return False
                
        except Exception as e:
            self.logger.exception(f"Error processing {file_path}: {e}")
            self.db.update_status(file_id, "ERROR", error_message=str(e))
            return False

def run_processor(db_path, username, password, log_queue, file_id, file_path, ed2k, file_size):
    """Entry point for multiprocessing."""
    processor = ProcessorWorker(db_path, username, password, log_queue)
    return processor.process_file(file_id, file_path, ed2k, file_size)
