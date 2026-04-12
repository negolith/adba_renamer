import time
import os
import logging
from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler
from common.database import Database
from common.logger import get_logger, worker_configurer

class WatchFolderHandler(FileSystemEventHandler):
    def __init__(self, db_path, extensions, log_queue=None):
        if log_queue:
            worker_configurer(log_queue)
        self.logger = get_logger("Scanner")
        self.db = Database(db_path)
        self.extensions = extensions or ['.mkv', '.mp4', '.avi', '.ogm']

    def on_created(self, event):
        if event.is_directory:
            return
        self._process_file(event.src_path)

    def on_moved(self, event):
        if event.is_directory:
            return
        self._process_file(event.dest_path)

    def _process_file(self, file_path):
        ext = os.path.splitext(file_path)[1].lower()
        if ext in self.extensions:
            # Check if file is still being written
            # (Simple check: if size doesn't change for a bit)
            # For a more robust app, we might wait or retry
            self.logger.info(f"New file detected: {file_path}")
            file_size = os.path.getsize(file_path)
            if self.db.add_file(file_path, file_size):
                self.logger.info(f"File registered in database: {file_path}")
            else:
                self.logger.debug(f"File already in database or failed to add: {file_path}")

class ScannerWorker:
    def __init__(self, db_path, watch_folders, extensions=None, log_queue=None):
        self.db_path = db_path
        self.watch_folders = watch_folders
        self.extensions = extensions
        self.log_queue = log_queue
        if log_queue:
            worker_configurer(log_queue)
        self.logger = get_logger("ScannerWorker")
        self.observer = Observer()

    def start(self):
        self.logger.info(f"Starting scanner for folders: {self.watch_folders}")
        
        # Initial scan
        for folder in self.watch_folders:
            if os.path.exists(folder):
                self._initial_scan(folder)
            else:
                self.logger.warning(f"Watch folder does not exist: {folder}")
        
        # Start watching
        handler = WatchFolderHandler(self.db_path, self.extensions, self.log_queue)
        for folder in self.watch_folders:
            if os.path.exists(folder):
                self.observer.schedule(handler, folder, recursive=True)
        
        self.observer.start()
        try:
            while True:
                time.sleep(1)
        except KeyboardInterrupt:
            self.observer.stop()
        self.observer.join()

    def _initial_scan(self, folder):
        self.logger.info(f"Performing initial scan of {folder}")
        db = Database(self.db_path)
        valid_extensions = self.extensions or ['.mkv', '.mp4', '.avi', '.ogm']
        
        for root, _, files in os.walk(folder):
            for file in files:
                ext = os.path.splitext(file)[1].lower()
                if ext in valid_extensions:
                    file_path = os.path.join(root, file)
                    file_size = os.path.getsize(file_path)
                    if db.add_file(file_path, file_size):
                        self.logger.info(f"Initial scan: found and registered {file_path}")

def run_scanner(db_path, watch_folders, log_queue, extensions=None):
    """Entry point for multiprocessing."""
    scanner = ScannerWorker(db_path, watch_folders, extensions, log_queue)
    scanner.start()
