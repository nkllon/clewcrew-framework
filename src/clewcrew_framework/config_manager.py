"""
Config Manager: Centralized configuration management system.

Provides configuration loading, validation, and management capabilities.
"""

from typing import Dict, Any, Optional, List
from dataclasses import dataclass
from pathlib import Path
import os
import logging
from datetime import datetime

from clewcrew_common.file_ops import FileOperations
from clewcrew_common.validation import ValidationUtils


@dataclass
class ConfigSource:
    """Configuration source information."""

    path: str
    type: str  # 'file', 'environment', 'default'
    last_modified: Optional[datetime] = None
    priority: int = 0


class ConfigManager:
    """Centralized configuration management."""

    def __init__(self, config_dirs: Optional[List[str]] = None):
        self.config_dirs = config_dirs or ["./config", "./conf"]
        self.config: Dict[str, Any] = {}
        self.sources: List[ConfigSource] = []
        self.file_ops = FileOperations()
        self.validator = ValidationUtils()
        self.logger = logging.getLogger(__name__)

        # Ensure config directories exist
        for config_dir in self.config_dirs:
            self.file_ops.ensure_directory(config_dir)

    def load_config(self, config_path: Optional[str] = None) -> Dict[str, Any]:
        """Load configuration from files and environment."""
        if config_path:
            self._load_file_config(config_path)

        # Load from config directories
        for config_dir in self.config_dirs:
            self._load_directory_config(config_dir)

        # Load environment variables
        self._load_environment_config()

        # Load defaults
        self._load_default_config()

        self.logger.info(f"Configuration loaded with {len(self.config)} keys")
        return self.config.copy()

    def _load_file_config(self, config_path: str) -> None:
        """Load configuration from a specific file."""
        try:
            if config_path.endswith(".json"):
                config_data = self.file_ops.read_json(config_path)
            elif config_path.endswith(".yaml") or config_path.endswith(".yml"):
                config_data = self.file_ops.read_yaml(config_path)
            else:
                self.logger.warning(f"Unsupported config file type: {config_path}")
                return

            self.config.update(config_data)

            # Record source
            source = ConfigSource(
                path=config_path,
                type="file",
                last_modified=datetime.fromtimestamp(Path(config_path).stat().st_mtime),
                priority=100,
            )
            self.sources.append(source)

            self.logger.info(f"Loaded config file: {config_path}")

        except Exception as e:
            self.logger.error(f"Failed to load config file {config_path}: {e}")

    def _load_directory_config(self, config_dir: str) -> None:
        """Load configuration from a directory."""
        try:
            config_path = Path(config_dir)
            if not config_path.exists():
                return

            # Look for config files
            config_files = []
            for ext in [".json", ".yaml", ".yml"]:
                config_files.extend(config_path.glob(f"*{ext}"))

            # Sort by priority (alphabetical order)
            config_files.sort()

            for config_file in config_files:
                self._load_file_config(str(config_file))

        except Exception as e:
            self.logger.error(f"Failed to load config directory {config_dir}: {e}")

    def _load_environment_config(self) -> None:
        """Load configuration from environment variables."""
        env_config = {}

        # Look for environment variables with CLEWCREW_ prefix
        for key, value in os.environ.items():
            if key.startswith("CLEWCREW_"):
                # Convert CLEWCREW_DB_HOST to db.host
                config_key = key[9:].lower().replace("_", ".")
                env_config[config_key] = value

        if env_config:
            self.config.update(env_config)

            # Record source
            source = ConfigSource(path="environment", type="environment", priority=200)
            self.sources.append(source)

            self.logger.info(f"Loaded {len(env_config)} environment config keys")

    def _load_default_config(self) -> None:
        """Load default configuration values."""
        default_config = {
            "logging": {
                "level": "INFO",
                "format": "%(asctime)s - %(name)s - %(levelname)s - %(message)s",
            },
            "database": {"host": "localhost", "port": 5432, "timeout": 30},
            "api": {"host": "0.0.0.0", "port": 8000, "workers": 4},
            "security": {"secret_key": None, "token_expiry": 3600, "max_attempts": 3},
        }

        # Only set defaults for keys that don't exist
        for key, value in default_config.items():
            if key not in self.config:
                self.config[key] = value
            elif isinstance(value, dict) and isinstance(self.config[key], dict):
                # Merge nested dictionaries
                for subkey, subvalue in value.items():
                    if subkey not in self.config[key]:
                        self.config[key][subkey] = subvalue

        # Record source
        source = ConfigSource(path="defaults", type="default", priority=0)
        self.sources.append(source)

    def get(self, key: str, default: Any = None) -> Any:
        """Get a configuration value using dot notation."""
        keys = key.split(".")
        value = self.config

        try:
            for k in keys:
                value = value[k]
            return value
        except (KeyError, TypeError):
            return default

    def set(self, key: str, value: Any) -> None:
        """Set a configuration value using dot notation."""
        keys = key.split(".")
        config = self.config

        # Navigate to the parent of the target key
        for k in keys[:-1]:
            if k not in config:
                config[k] = {}
            config = config[k]

        # Set the value
        config[keys[-1]] = value
        self.logger.debug(f"Config updated: {key} = {value}")

    def has(self, key: str) -> bool:
        """Check if a configuration key exists."""
        return self.get(key) is not None

    def validate_config(self, schema: Dict[str, Any]) -> bool:
        """Validate configuration against a schema."""
        try:
            return self.validator.validate_dict(self.config, schema)
        except Exception as e:
            self.logger.error(f"Configuration validation failed: {e}")
            return False

    def export_config(self, filepath: str, format: str = "json") -> None:
        """Export current configuration to a file."""
        try:
            if format.lower() == "json":
                self.file_ops.write_json(filepath, self.config)
            elif format.lower() in ["yaml", "yml"]:
                self.file_ops.write_yaml(filepath, self.config)
            else:
                raise ValueError(f"Unsupported export format: {format}")

            self.logger.info(f"Configuration exported to: {filepath}")

        except Exception as e:
            self.logger.error(f"Failed to export configuration: {e}")
            raise

    def reload_config(self) -> Dict[str, Any]:
        """Reload configuration from all sources."""
        self.config.clear()
        self.sources.clear()
        return self.load_config()

    def get_config_sources(self) -> List[ConfigSource]:
        """Get information about configuration sources."""
        return self.sources.copy()

    def get_config_summary(self) -> Dict[str, Any]:
        """Get a summary of the current configuration."""
        return {
            "total_keys": len(self.config),
            "sources": len(self.sources),
            "source_types": list(set(source.type for source in self.sources)),
            "last_modified": max(
                (
                    source.last_modified
                    for source in self.sources
                    if source.last_modified
                ),
                default=None,
            ),
        }
