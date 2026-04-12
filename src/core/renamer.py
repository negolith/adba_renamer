import os
import shutil
import logging
import sys
from typing import Optional

# Add adba to sys.path to ensure we can import it correctly
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'adba')))

from adba import aniDBfileInfo as fileInfo
from common.database import Database
from common.logger import get_logger, worker_configurer
from common.config import DEFAULT_CONFIG

class RenamerWorker:
    """
    Worker that renames and moves files based on metadata and user-defined templates.
    """
    def __init__(self, db_path: str, output_path: str, config_path: str = "config.yaml", log_queue=None):
        if log_queue:
            worker_configurer(log_queue)
        
        self.logger = get_logger("Renamer")
        self.db = Database(db_path)
        self.output_path = output_path
        self.config_path = config_path
        
        # Point adba's cache to a unique location for this process to prevent race conditions.
        # adba's get_ED2K uses a global attribute on the function to store the cache,
        # which can lead to PermissionErrors when multiple processes try to write to the same pickle file.
        import uuid
        self.cache_loc = os.path.join(os.path.dirname(db_path), f".adba_renamer_{uuid.uuid4().hex}.tmp")

    def get_template(self) -> str:
        """Loads the current renaming template from the configuration file."""
        from common.config import Config
        cfg = Config(self.config_path)
        return cfg.get("renaming.template", DEFAULT_CONFIG["renaming"]["template"])

    def process_file(self, file_id: int, file_data: dict) -> bool:
        """
        Renames and moves a file using its metadata.
        """
        try:
            old_path = file_data['file_path']
            expected_ed2k = file_data.get('ed2k')
            if not os.path.exists(old_path):
                self.logger.error(f"Source file not found: {old_path}")
                self.db.update_status(file_id, "ERROR", error_message="Source file not found")
                return False

            # Load the current template from the config file before processing
            template = self.get_template()

            # Clean up metadata for formatting (handle Nones)
            clean_data = {k: (v if v is not None else "") for k, v in file_data.items()}
            
            # 1. Field Post-processing: Apply formatting to common fields
            # Pad epno to 2 digits if it's numeric and less than 100
            try:
                epno_val = str(clean_data.get('epno', ''))
                # Handle cases like "02v3"
                import re
                match = re.match(r'^(\d+)', epno_val)
                if match:
                    base_ep = match.group(1)
                    suffix = epno_val[len(base_ep):]
                    # Only pad if it's less than 2 digits (e.g., '2' -> '02', but '102' stays '102')
                    if len(base_ep) < 2:
                        clean_data['epno'] = base_ep.zfill(2) + suffix
                    else:
                        clean_data['epno'] = epno_val
            except (ValueError, TypeError):
                pass

            # Ensure crc32 is uppercase for the template if it exists
            if 'crc32' in clean_data and clean_data['crc32']:
                clean_data['crc32'] = str(clean_data['crc32']).upper()

            # Normalize other common fields if needed (e.g. state can indicate version)
            # AniDB state bitmask might contain version info but we usually get epno directly with 'v' suffix

            # 2. Better Special Character Handling: Sanitize for file system safety
            # Characters that are often problematic in AniDB titles or Windows filesystems
            for k in ['romaji_name', 'ep_name', 'group_name', 'group_short_name']:
                if k in clean_data:
                    clean_data[k] = self._sanitize_filename(str(clean_data[k]))

            # Format new filename
            try:
                new_filename = template.format(**clean_data)
            except KeyError as e:
                self.logger.error(f"Template formatting failed: missing key {e}")
                self.db.update_status(file_id, "ERROR", error_message=f"Template error: missing {e}")
                return False

            # Ensure target directory structure exists
            # Convention: Anime Title / New Filename.ext
            # We sanitize the romaji_name separately for the directory path
            sanitized_title = clean_data['romaji_name']
            target_dir = os.path.join(self.output_path, sanitized_title)
            if not os.path.exists(target_dir):
                os.makedirs(target_dir, exist_ok=True)
            
            new_path = os.path.join(target_dir, new_filename)
            
            if os.path.normpath(old_path) == os.path.normpath(new_path):
                self.logger.info(f"File is already in target location: {new_path}")
                self.db.update_status(file_id, "COMPLETED", target_path=new_path)
                return True

            # Handle conflicts
            if os.path.exists(new_path):
                self.logger.warning(f"Target file already exists: {new_path}")
                self.db.update_status(file_id, "ERROR", error_message="Target file already exists")
                return False

            self.logger.info(f"Moving {old_path} to {new_path}")
            if self._safe_move(old_path, new_path, expected_ed2k):
                self.db.update_status(file_id, "COMPLETED", target_path=new_path)
                return True
            else:
                self.logger.error(f"Failed to move file safely: {old_path}")
                self.db.update_status(file_id, "ERROR", error_message="Safe move failed")
                return False

        except Exception as e:
            self.logger.exception(f"Error renaming {file_data.get('file_path')}: {e}")
            self.db.update_status(file_id, "ERROR", error_message=str(e))
            return False

    def _safe_move(self, src: str, dst: str, expected_ed2k: Optional[str] = None) -> bool:
        """Moves a file by copying, verifying, and then deleting the source."""
        try:
            # 1. Copy
            self.logger.debug(f"Copying {src} to {dst}")
            shutil.copy2(src, dst)
            
            # 2. Verify
            # Fast verification: Size check
            src_size = os.path.getsize(src)
            dst_size = os.path.getsize(dst)
            
            if src_size != dst_size:
                self.logger.error(f"Size mismatch after copy: {src} ({src_size}) -> {dst} ({dst_size})")
                if os.path.exists(dst):
                    os.remove(dst)
                return False
            
            # Strong verification: ED2K hash check if available
            if expected_ed2k:
                self.logger.debug(f"Verifying hash for {dst}")
                # We force hash on the destination file to ensure it's not corrupted
                # We use a temp cache for the renamer as well
                dst_hash = fileInfo.get_ED2K(dst, forceHash=True, cacheLocation=self.cache_loc)
                
                if dst_hash != expected_ed2k:
                    self.logger.error(f"Hash mismatch after copy: Expected {expected_ed2k}, got {dst_hash}")
                    if os.path.exists(dst):
                        os.remove(dst)
                    return False
                
                # Cleanup temp cache
                if os.path.exists(self.cache_loc):
                    try:
                        os.remove(self.cache_loc)
                    except:
                        pass
            
            # 3. Delete source
            self.logger.debug(f"Deleting source file {src}")
            os.remove(src)
            return True
            
        except Exception as e:
            self.logger.error(f"Safe move error: {e}")
            # Cleanup destination if it exists but failed to complete
            if os.path.exists(dst):
                try:
                    os.remove(dst)
                except:
                    pass
            return False

    def _sanitize_filename(self, filename: str) -> str:
        """Removes invalid filesystem characters and Windows-prohibited names."""
        # AniDB titles often contain characters that are problematic on Windows.
        # We replace some specific common characters with safer alternatives if needed.
        # For now, just remove invalid characters as per standard.
        
        invalid = '<>:"/\\|?*'
        for char in invalid:
            filename = filename.replace(char, '')
        
        # Windows doesn't like trailing dots or spaces
        filename = filename.strip('. ')
        
        # Reserved Windows filenames
        reserved = [
            "CON", "PRN", "AUX", "NUL", "COM1", "COM2", "COM3", "COM4", "COM5",
            "COM6", "COM7", "COM8", "COM9", "LPT1", "LPT2", "LPT3", "LPT4",
            "LPT5", "LPT6", "LPT7", "LPT8", "LPT9"
        ]
        if filename.upper() in reserved:
            filename = filename + "_"
            
        return filename if filename else "Unknown"

def run_renamer(db_path, output_path, config_path, log_queue, file_id, file_data):
    """Entry point for multiprocessing."""
    renamer = RenamerWorker(db_path, output_path, config_path, log_queue)
    return renamer.process_file(file_id, file_data)
