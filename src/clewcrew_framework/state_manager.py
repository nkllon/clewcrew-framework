"""
State Manager: Centralized state management for clewcrew workflows.

Provides persistent, versioned state storage and management.
"""

from typing import Dict, Any, Optional, List
from dataclasses import dataclass, field
from datetime import datetime
import logging

from clewcrew_common.file_ops import FileOperations


@dataclass
class StateSnapshot:
    """Snapshot of state at a point in time."""

    timestamp: datetime
    data: Dict[str, Any]
    version: str
    metadata: Dict[str, Any] = field(default_factory=dict)


class StateManager:
    """Centralized state management for workflows."""

    def __init__(self, storage_path: str = "./state"):
        self.storage_path = storage_path
        self.file_ops = FileOperations()
        self.current_state: Dict[str, Any] = {}
        self.history: List[StateSnapshot] = []
        self.logger = logging.getLogger(__name__)

        # Ensure storage directory exists
        self.file_ops.ensure_directory(storage_path)

    def set_state(self, key: str, value: Any) -> None:
        """Set a state value."""
        self.current_state[key] = value
        self.logger.debug(f"State updated: {key} = {value}")

    def get_state(self, key: str, default: Any = None) -> Any:
        """Get a state value."""
        return self.current_state.get(key, default)

    def get_all_state(self) -> Dict[str, Any]:
        """Get all current state."""
        return self.current_state.copy()

    def delete_state(self, key: str) -> None:
        """Delete a state value."""
        if key in self.current_state:
            del self.current_state[key]
            self.logger.debug(f"State deleted: {key}")

    def clear_state(self) -> None:
        """Clear all state."""
        self.current_state.clear()
        self.logger.info("All state cleared")

    def save_snapshot(
        self, version: str, metadata: Optional[Dict[str, Any]] = None
    ) -> None:
        """Save current state as a snapshot."""
        snapshot = StateSnapshot(
            timestamp=datetime.now(),
            data=self.current_state.copy(),
            version=version,
            metadata=metadata or {},
        )

        self.history.append(snapshot)

        # Save to file
        filename = (
            f"snapshot_{version}_{snapshot.timestamp.strftime('%Y%m%d_%H%M%S')}.json"
        )
        filepath = f"{self.storage_path}/{filename}"

        snapshot_data = {
            "timestamp": snapshot.timestamp.isoformat(),
            "data": snapshot.data,
            "version": snapshot.version,
            "metadata": snapshot.metadata,
        }

        self.file_ops.write_json(filepath, snapshot_data)
        self.logger.info(f"Snapshot saved: {filename}")

    def load_snapshot(self, version: str) -> Optional[StateSnapshot]:
        """Load a specific snapshot by version."""
        for snapshot in reversed(self.history):
            if snapshot.version == version:
                self.current_state = snapshot.data.copy()
                self.logger.info(f"Loaded snapshot: {version}")
                return snapshot
        return None

    def get_snapshot_history(self) -> List[StateSnapshot]:
        """Get all available snapshots."""
        return self.history.copy()

    def export_state(self, filepath: str) -> None:
        """Export current state to a file."""
        export_data = {
            "exported_at": datetime.now().isoformat(),
            "state": self.current_state,
            "snapshot_count": len(self.history),
        }

        self.file_ops.write_json(filepath, export_data)
        self.logger.info(f"State exported to: {filepath}")

    def import_state(self, filepath: str) -> None:
        """Import state from a file."""
        try:
            import_data = self.file_ops.read_json(filepath)
            if "state" in import_data:
                self.current_state.update(import_data["state"])
                self.logger.info(f"State imported from: {filepath}")
            else:
                raise ValueError("Invalid state file format")
        except Exception as e:
            self.logger.error(f"Failed to import state: {e}")
            raise
