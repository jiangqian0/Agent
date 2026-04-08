from enum import Enum
from dataclasses import dataclass, field
from typing import Callable, Dict, Any, List
import time


class EventType(str, Enum):
    SESSION_CREATED = "session_created"
    SESSION_ENDED = "session_ended"
    MEMORY_ADDED = "memory_added"
    MEMORY_RETRIEVED = "memory_retrieved"
    REFLECTION_SAVED = "reflection_saved"
    KNOWLEDGE_EXTRACTED = "knowledge_extracted"
    COMPACTION_TRIGGERED = "compaction_triggered"
    TOOL_EXECUTED = "tool_executed"


@dataclass
class Event:
    event_type: EventType
    data: Dict[str, Any]
    timestamp: int = field(default_factory=lambda: int(time.time() * 1000))


class EventBus:
    def __init__(self):
        self._subscribers: Dict[EventType, List[Callable]] = {}
        self._global_handlers: List[Callable] = []

    def subscribe(self, event_type: EventType, handler: Callable) -> None:
        if event_type not in self._subscribers:
            self._subscribers[event_type] = []
        if handler not in self._subscribers[event_type]:
            self._subscribers[event_type].append(handler)

    def unsubscribe(self, event_type: EventType, handler: Callable) -> None:
        if event_type in self._subscribers:
            self._subscribers[event_type] = [
                h for h in self._subscribers[event_type] if h != handler
            ]

    def subscribe_global(self, handler: Callable) -> None:
        if handler not in self._global_handlers:
            self._global_handlers.append(handler)

    def emit(self, event_type: EventType, data: Dict[str, Any] = None) -> None:
        event = Event(event_type=event_type, data=data or {})
        for handler in self._global_handlers:
            try:
                handler(event)
            except Exception as e:
                print(f"[EventBus] Global handler error: {e}")

        if event_type in self._subscribers:
            for handler in self._subscribers[event_type]:
                try:
                    handler(event)
                except Exception as e:
                    print(f"[EventBus] Handler error for {event_type}: {e}")


_event_bus: EventBus = None


def get_event_bus() -> EventBus:
    global _event_bus
    if _event_bus is None:
        _event_bus = EventBus()
    return _event_bus
