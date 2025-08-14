"""
clewcrew-framework: Core framework for the clewcrew hallucination detection system.

This package provides the foundational framework components including:
- Workflow orchestration
- State management
- Event handling
- Plugin system
- Configuration management
"""

from .workflow_engine import WorkflowEngine
from .state_manager import StateManager
from .event_bus import EventBus
from .plugin_manager import PluginManager
from .config_manager import ConfigManager

__version__ = "0.1.0"
__all__ = [
    "WorkflowEngine",
    "StateManager",
    "EventBus",
    "PluginManager",
    "ConfigManager",
]
