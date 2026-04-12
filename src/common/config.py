import yaml
import os
import logging

logger = logging.getLogger(__name__)

DEFAULT_CONFIG = {
    "anidb": {
        "username": "",
        "password": "",
        "api_key": "",
    },
    "paths": {
        "watch_folders": [],
        "output_destination": "",
        "db_path": "adba_renamer.db",
        "log_path": "adba_renamer.log",
    },
    "renaming": {
        "template": "{romaji_name} - {epno} [{group_short_name}][{crc32}].{file_type_extension}",
        "move_files": True,
        "conflict_strategy": "error", # error, skip, rename
    },
    "scanning": {
        "interval": 300, # seconds for scheduled scan
        "use_watchdog": True,
    }
}

class Config:
    def __init__(self, config_path="config.yaml"):
        self.config_path = config_path
        self.data = DEFAULT_CONFIG.copy()
        self.load()

    def load(self):
        if os.path.exists(self.config_path):
            try:
                with open(self.config_path, 'r') as f:
                    user_config = yaml.safe_load(f)
                    if user_config:
                        self._deep_update(self.data, user_config)
                logger.info(f"Configuration loaded from {self.config_path}")
            except Exception as e:
                logger.error(f"Failed to load configuration: {e}")
        else:
            logger.info(f"No configuration file found at {self.config_path}, using defaults")
            self.save()

    def save(self):
        try:
            with open(self.config_path, 'w') as f:
                yaml.dump(self.data, f, default_flow_style=False)
            logger.info(f"Configuration saved to {self.config_path}")
        except Exception as e:
            logger.error(f"Failed to save configuration: {e}")

    def _deep_update(self, base_dict, update_dict):
        for key, value in update_dict.items():
            if isinstance(value, dict) and key in base_dict and isinstance(base_dict[key], dict):
                self._deep_update(base_dict[key], value)
            else:
                base_dict[key] = value

    def get(self, key_path, default=None):
        """Get a value using dot notation, e.g., 'anidb.username'"""
        keys = key_path.split('.')
        val = self.data
        try:
            for key in keys:
                val = val[key]
            return val
        except (KeyError, TypeError):
            return default

    def set(self, key_path, value):
        """Set a value using dot notation, e.g., 'anidb.username'"""
        keys = key_path.split('.')
        val = self.data
        try:
            for key in keys[:-1]:
                val = val[key]
            val[keys[-1]] = value
            self.save()
        except (KeyError, TypeError) as e:
            logger.error(f"Failed to set configuration key {key_path}: {e}")
