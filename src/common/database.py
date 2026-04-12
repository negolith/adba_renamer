import sqlite3
import os
import logging

logger = logging.getLogger(__name__)

class Database:
    def __init__(self, db_path):
        self.db_path = os.path.abspath(db_path)
        self._initialize()

    def _get_connection(self):
        return sqlite3.connect(self.db_path)

    def _initialize(self):
        with self._get_connection() as conn:
            cursor = conn.cursor()
            # Table for files being processed
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS files (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    file_path TEXT UNIQUE,
                    file_size INTEGER,
                    status TEXT, -- PENDING, HASHING, HASHED, MATCHED, COMPLETED, ERROR
                    
                    -- AniDB/ADBA Metadata
                    aid INTEGER,
                    fid INTEGER,
                    gid INTEGER,
                    eid INTEGER,
                    ed2k TEXT,
                    crc32 TEXT,
                    
                    group_short_name TEXT,
                    group_name TEXT,
                    state INTEGER,
                    
                    romaji_name TEXT,
                    type TEXT,
                    anime_total_episodes INTEGER,
                    highest_episode_number INTEGER,
                    
                    epno TEXT,
                    ep_name TEXT,
                    
                    anidb_file_name TEXT,
                    file_type_extension TEXT,
                    
                    -- Processing logic
                    target_path TEXT,
                    error_message TEXT,
                    added_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            ''')
            
            # Index for performance
            cursor.execute('CREATE INDEX IF NOT EXISTS idx_files_status ON files(status)')
            cursor.execute('CREATE INDEX IF NOT EXISTS idx_files_ed2k ON files(ed2k)')
            cursor.execute('CREATE INDEX IF NOT EXISTS idx_files_aid ON files(aid)')
            
            conn.commit()
        logger.info(f"Database initialized at {self.db_path}")

    def add_file(self, file_path, file_size=None):
        try:
            with self._get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute(
                    "INSERT OR IGNORE INTO files (file_path, file_size, status) VALUES (?, ?, 'PENDING')",
                    (file_path, file_size)
                )
                conn.commit()
                return cursor.rowcount > 0
        except Exception as e:
            logger.error(f"Failed to add file to database: {e}")
            return False

    def update_status(self, file_id, status, **kwargs):
        if not kwargs:
            query = "UPDATE files SET status = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?"
            values = [status, file_id]
        else:
            updates = [f"{k} = ?" for k in kwargs.keys()]
            updates.append("status = ?")
            updates.append("updated_at = CURRENT_TIMESTAMP")
            
            values = list(kwargs.values())
            values.append(status)
            values.append(file_id)
            
            query = f"UPDATE files SET {', '.join(updates)} WHERE id = ?"
        
        try:
            with self._get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute(query, values)
                conn.commit()
        except Exception as e:
            logger.error(f"Failed to update file status: {e}")

    def get_pending_files(self, status='PENDING'):
        try:
            with self._get_connection() as conn:
                conn.row_factory = sqlite3.Row
                cursor = conn.cursor()
                cursor.execute("SELECT * FROM files WHERE status = ?", (status,))
                return [dict(row) for row in cursor.fetchall()]
        except Exception as e:
            logger.error(f"Failed to fetch files from database: {e}")
            return []

    def get_file_by_path(self, file_path):
        try:
            with self._get_connection() as conn:
                conn.row_factory = sqlite3.Row
                cursor = conn.cursor()
                cursor.execute("SELECT * FROM files WHERE file_path = ?", (file_path,))
                row = cursor.fetchone()
                return dict(row) if row else None
        except Exception as e:
            logger.error(f"Failed to fetch file by path: {e}")
            return None
