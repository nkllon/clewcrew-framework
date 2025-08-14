"""
Plugin Manager: Dynamic plugin loading and management system.

Provides plugin discovery, loading, and lifecycle management.
"""

from typing import Dict, Any, List, Optional, Type
from dataclasses import dataclass, field
from pathlib import Path
import importlib
import importlib.util
import logging
from abc import ABC, abstractmethod

from clewcrew_common.file_ops import FileOperations


class PluginInterface(ABC):
    """Base interface for all plugins."""

    @abstractmethod
    def initialize(self, config: Dict[str, Any]) -> None:
        """Initialize the plugin with configuration."""
        pass

    @abstractmethod
    def start(self) -> None:
        """Start the plugin."""
        pass

    @abstractmethod
    def stop(self) -> None:
        """Stop the plugin."""
        pass

    @abstractmethod
    def get_info(self) -> Dict[str, Any]:
        """Get plugin information."""
        pass


@dataclass
class PluginInfo:
    """Plugin metadata and information."""

    name: str
    version: str
    description: str
    author: str
    plugin_class: Type[PluginInterface]
    config_schema: Optional[Dict[str, Any]] = None
    dependencies: List[str] = field(default_factory=list)
    tags: List[str] = field(default_factory=list)


class PluginManager:
    """Manages plugin discovery, loading, and lifecycle."""

    def __init__(self, plugin_dirs: Optional[List[str]] = None):
        self.plugin_dirs = plugin_dirs or ["./plugins"]
        self.plugins: Dict[str, PluginInfo] = {}
        self.active_plugins: Dict[str, PluginInterface] = {}
        self.file_ops = FileOperations()
        self.logger = logging.getLogger(__name__)

        # Ensure plugin directories exist
        for plugin_dir in self.plugin_dirs:
            self.file_ops.ensure_directory(plugin_dir)

    def discover_plugins(self) -> List[str]:
        """Discover available plugins in plugin directories."""
        discovered = []

        for plugin_dir in self.plugin_dirs:
            if not Path(plugin_dir).exists():
                continue

            for item in Path(plugin_dir).iterdir():
                if item.is_dir() and (item / "__init__.py").exists():
                    discovered.append(str(item))
                elif item.is_file() and item.suffix == ".py":
                    discovered.append(str(item))

        self.logger.info(f"Discovered {len(discovered)} potential plugins")
        return discovered

    def load_plugin(self, plugin_path: str) -> Optional[PluginInfo]:
        """Load a plugin from a path."""
        try:
            plugin_path_obj = Path(plugin_path)

            if plugin_path_obj.is_file():
                # Load from single file
                return self._load_file_plugin(plugin_path_obj)
            elif plugin_path_obj.is_dir():
                # Load from directory
                return self._load_directory_plugin(plugin_path_obj)
            else:
                self.logger.error(f"Invalid plugin path: {plugin_path}")
                return None

        except Exception as e:
            self.logger.error(f"Failed to load plugin {plugin_path}: {e}")
            return None

    def _load_file_plugin(self, file_path: Path) -> Optional[PluginInfo]:
        """Load a plugin from a single Python file."""
        try:
            # Load the module
            spec = importlib.util.spec_from_file_location(
                f"plugin_{file_path.stem}", file_path
            )
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)

            # Find plugin class
            plugin_class = self._find_plugin_class(module)
            if not plugin_class:
                return None

            # Create plugin info
            plugin_info = PluginInfo(
                name=file_path.stem,
                version=getattr(module, "__version__", "0.1.0"),
                description=getattr(module, "__description__", "No description"),
                author=getattr(module, "__author__", "Unknown"),
                plugin_class=plugin_class,
                config_schema=getattr(module, "__config_schema__", None),
                dependencies=getattr(module, "__dependencies__", []),
                tags=getattr(module, "__tags__", []),
            )

            self.plugins[plugin_info.name] = plugin_info
            self.logger.info(f"Loaded file plugin: {plugin_info.name}")
            return plugin_info

        except Exception as e:
            self.logger.error(f"Failed to load file plugin {file_path}: {e}")
            return None

    def _load_directory_plugin(self, dir_path: Path) -> Optional[PluginInfo]:
        """Load a plugin from a directory."""
        try:
            # Load the module
            spec = importlib.util.spec_from_file_location(
                f"plugin_{dir_path.name}", dir_path / "__init__.py"
            )
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)

            # Find plugin class
            plugin_class = self._find_plugin_class(module)
            if not plugin_class:
                return None

            # Create plugin info
            plugin_info = PluginInfo(
                name=dir_path.name,
                version=getattr(module, "__version__", "0.1.0"),
                description=getattr(module, "__description__", "No description"),
                author=getattr(module, "__author__", "Unknown"),
                plugin_class=plugin_class,
                config_schema=getattr(module, "__config_schema__", None),
                dependencies=getattr(module, "__dependencies__", []),
                tags=getattr(module, "__tags__", []),
            )

            self.plugins[plugin_info.name] = plugin_info
            self.logger.info(f"Loaded directory plugin: {plugin_info.name}")
            return plugin_info

        except Exception as e:
            self.logger.error(f"Failed to load directory plugin {dir_path}: {e}")
            return None

    def _find_plugin_class(self, module) -> Optional[Type[PluginInterface]]:
        """Find a plugin class in a module."""
        for attr_name in dir(module):
            attr = getattr(module, attr_name)
            if (
                isinstance(attr, type)
                and issubclass(attr, PluginInterface)
                and attr != PluginInterface
            ):
                return attr
        return None

    def activate_plugin(
        self, plugin_name: str, config: Optional[Dict[str, Any]] = None
    ) -> bool:
        """Activate a loaded plugin."""
        if plugin_name not in self.plugins:
            self.logger.error(f"Plugin not found: {plugin_name}")
            return False

        if plugin_name in self.active_plugins:
            self.logger.warning(f"Plugin already active: {plugin_name}")
            return True

        try:
            plugin_info = self.plugins[plugin_name]
            plugin_instance = plugin_info.plugin_class()

            # Initialize with config
            plugin_instance.initialize(config or {})

            # Start the plugin
            plugin_instance.start()

            self.active_plugins[plugin_name] = plugin_instance
            self.logger.info(f"Plugin activated: {plugin_name}")
            return True

        except Exception as e:
            self.logger.error(f"Failed to activate plugin {plugin_name}: {e}")
            return False

    def deactivate_plugin(self, plugin_name: str) -> bool:
        """Deactivate an active plugin."""
        if plugin_name not in self.active_plugins:
            self.logger.warning(f"Plugin not active: {plugin_name}")
            return False

        try:
            plugin_instance = self.active_plugins[plugin_name]
            plugin_instance.stop()

            del self.active_plugins[plugin_name]
            self.logger.info(f"Plugin deactivated: {plugin_name}")
            return True

        except Exception as e:
            self.logger.error(f"Failed to deactivate plugin {plugin_name}: {e}")
            return False

    def get_plugin_info(self, plugin_name: str) -> Optional[PluginInfo]:
        """Get information about a plugin."""
        return self.plugins.get(plugin_name)

    def get_all_plugins(self) -> Dict[str, PluginInfo]:
        """Get all loaded plugins."""
        return self.plugins.copy()

    def get_active_plugins(self) -> Dict[str, PluginInterface]:
        """Get all active plugins."""
        return self.active_plugins.copy()

    def reload_plugin(self, plugin_name: str) -> bool:
        """Reload a plugin."""
        if plugin_name in self.active_plugins:
            self.deactivate_plugin(plugin_name)

        # Remove from loaded plugins
        if plugin_name in self.plugins:
            del self.plugins[plugin_name]

        # Reload
        plugin_paths = self.discover_plugins()
        for path in plugin_paths:
            if Path(path).name == plugin_name or Path(path).stem == plugin_name:
                self.load_plugin(path)
                break

        return plugin_name in self.plugins
