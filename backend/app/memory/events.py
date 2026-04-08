import time
from typing import List, Dict, Any, Callable, Optional
from dataclasses import dataclass, field
from enum import Enum


class MemoryEventType(Enum):
    SESSION_CREATED = "session_created"
    SESSION_ENDED = "session_ended"
    MEMORY_ADDED = "memory_added"
    MEMORY_RETRIEVED = "memory_retrieved"
    MEMORY_UPDATED = "memory_updated"
    REFLECTION_SAVED = "reflection_saved"
    KNOWLEDGE_EXTRACTED = "knowledge_extracted"
    COMPACTION_TRIGGERED = "compaction_triggered"
    WORKING_MEMORY_CLEARED = "working_memory_cleared"


@dataclass
class MemoryEvent:
    event_type: MemoryEventType
    data: Dict[str, Any]
    timestamp: int = field(default_factory=lambda: int(time.time() * 1000))


class EventBus:
    def __init__(self):
        self._subscribers: Dict[MemoryEventType, List[Callable]] = {}
        self._global_subscribers: List[Callable] = []

    def subscribe(self, event_type: MemoryEventType, handler: Callable) -> None:
        if event_type not in self._subscribers:
            self._subscribers[event_type] = []
        if handler not in self._subscribers[event_type]:
            self._subscribers[event_type].append(handler)

    def unsubscribe(self, event_type: MemoryEventType, handler: Callable) -> None:
        if event_type in self._subscribers:
            if handler in self._subscribers[event_type]:
                self._subscribers[event_type].remove(handler)

    def subscribe_global(self, handler: Callable) -> None:
        if handler not in self._global_subscribers:
            self._global_subscribers.append(handler)

    def unsubscribe_global(self, handler: Callable) -> None:
        if handler in self._global_subscribers:
            self._global_subscribers.remove(handler)

    def publish(self, event: MemoryEvent) -> None:
        if event.event_type in self._subscribers:
            for handler in self._subscribers[event.event_type]:
                try:
                    handler(event)
                except Exception as e:
                    print(f"[EventBus] Handler error for {event.event_type}: {e}")

        for handler in self._global_subscribers:
            try:
                handler(event)
            except Exception as e:
                print(f"[EventBus] Global handler error: {e}")

    def emit(self, event_type: MemoryEventType, data: Dict[str, Any] = None) -> None:
        event = MemoryEvent(event_type=event_type, data=data or {})
        self.publish(event)


_event_bus = None


def get_event_bus() -> EventBus:
    global _event_bus
    if _event_bus is None:
        _event_bus = EventBus()
    return _event_bus
