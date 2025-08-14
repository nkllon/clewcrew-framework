"""
Event Bus: Asynchronous event handling and messaging system.

Provides pub/sub messaging, event routing, and async event processing.
"""

from typing import Dict, Any, List, Callable, Optional, Set
from dataclasses import dataclass, field
from enum import Enum
import asyncio
import logging
from datetime import datetime

from clewcrew_common.async_utils import AsyncExecutor


class EventPriority(Enum):
    """Event priority levels."""

    LOW = 0
    NORMAL = 1
    HIGH = 2
    CRITICAL = 3


@dataclass
class Event:
    """Event object with metadata."""

    name: str
    data: Any
    timestamp: datetime = field(default_factory=datetime.now)
    priority: EventPriority = EventPriority.NORMAL
    source: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)


class EventBus:
    """Asynchronous event bus for workflow communication."""

    def __init__(self):
        self.subscribers: Dict[str, List[Callable]] = {}
        self.event_history: List[Event] = []
        self.executor = AsyncExecutor()
        self.logger = logging.getLogger(__name__)
        self._running = False
        self._event_queue: asyncio.Queue = asyncio.Queue()

    async def start(self) -> None:
        """Start the event bus."""
        self._running = True
        self.logger.info("Event bus started")

        # Start event processing loop
        asyncio.create_task(self._process_events())

    async def stop(self) -> None:
        """Stop the event bus."""
        self._running = False
        self.logger.info("Event bus stopped")

    def subscribe(self, event_name: str, callback: Callable) -> None:
        """Subscribe to an event type."""
        if event_name not in self.subscribers:
            self.subscribers[event_name] = []

        self.subscribers[event_name].append(callback)
        self.logger.debug(f"Subscribed to event: {event_name}")

    def unsubscribe(self, event_name: str, callback: Callable) -> None:
        """Unsubscribe from an event type."""
        if event_name in self.subscribers:
            try:
                self.subscribers[event_name].remove(callback)
                self.logger.debug(f"Unsubscribed from event: {event_name}")
            except ValueError:
                self.logger.warning(f"Callback not found for event: {event_name}")

    async def publish(self, event: Event) -> None:
        """Publish an event to all subscribers."""
        # Add to history
        self.event_history.append(event)

        # Add to processing queue
        await self._event_queue.put(event)
        self.logger.debug(f"Event published: {event.name}")

    async def publish_sync(self, event: Event) -> None:
        """Publish an event and wait for all handlers to complete."""
        if event.name in self.subscribers:
            handlers = self.subscribers[event.name]
            tasks = []

            for handler in handlers:
                try:
                    if asyncio.iscoroutinefunction(handler):
                        task = asyncio.create_task(handler(event))
                    else:
                        task = asyncio.create_task(
                            self.executor.run_in_executor(handler, event)
                        )
                    tasks.append(task)
                except Exception as e:
                    self.logger.error(f"Error creating handler task: {e}")

            if tasks:
                await asyncio.gather(*tasks, return_exceptions=True)

        # Add to history
        self.event_history.append(event)
        self.logger.debug(f"Sync event published: {event.name}")

    async def _process_events(self) -> None:
        """Process events from the queue."""
        while self._running:
            try:
                event = await asyncio.wait_for(self._event_queue.get(), timeout=1.0)
                await self._handle_event(event)
            except asyncio.TimeoutError:
                continue
            except Exception as e:
                self.logger.error(f"Error processing event: {e}")

    async def _handle_event(self, event: Event) -> None:
        """Handle a single event."""
        if event.name in self.subscribers:
            handlers = self.subscribers[event.name]

            for handler in handlers:
                try:
                    if asyncio.iscoroutinefunction(handler):
                        await handler(event)
                    else:
                        await self.executor.run_in_executor(handler, event)
                except Exception as e:
                    self.logger.error(f"Error in event handler: {e}")

    def get_event_history(self, event_name: Optional[str] = None) -> List[Event]:
        """Get event history, optionally filtered by event name."""
        if event_name:
            return [event for event in self.event_history if event.name == event_name]
        return self.event_history.copy()

    def clear_history(self) -> None:
        """Clear event history."""
        self.event_history.clear()
        self.logger.info("Event history cleared")

    def get_subscriber_count(self, event_name: str) -> int:
        """Get number of subscribers for an event type."""
        return len(self.subscribers.get(event_name, []))

    def get_all_event_types(self) -> Set[str]:
        """Get all registered event types."""
        return set(self.subscribers.keys())
