"""
Tests for the MemoryStore layer.
"""
import pytest
import time
import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))


class TestMemoryStore:
    """Test MemoryStore basic operations."""

    def test_save_and_get_memory(self, clean_memory_store):
        """Should save and retrieve a memory."""
        memory_id = clean_memory_store.save_memory({
            "content": "Test memory content",
            "source_type": "test",
        })
        assert memory_id is not None

        retrieved = clean_memory_store.get_memory(memory_id)
        assert retrieved is not None
        assert retrieved["content"] == "Test memory content"
        assert retrieved["source_type"] == "test"

    def test_get_memory_not_found(self, clean_memory_store):
        """Should return None for non-existent memory."""
        result = clean_memory_store.get_memory("non-existent-id")
        assert result is None

    def test_update_memory(self, clean_memory_store):
        """Should update memory fields."""
        memory_id = clean_memory_store.save_memory({
            "content": "Original",
            "confidence": 0.5,
        })
        result = clean_memory_store.update_memory(memory_id, {
            "content": "Updated",
            "confidence": 0.8,
        })
        assert result is True
        updated = clean_memory_store.get_memory(memory_id)
        assert updated["content"] == "Updated"
        assert updated["confidence"] == 0.8

    def test_delete_memory_soft(self, clean_memory_store):
        """Soft delete should mark as deleted."""
        memory_id = clean_memory_store.save_memory({"content": "To delete"})
        result = clean_memory_store.delete_memory(memory_id, soft=True)
        assert result is True
        # Should not be retrievable
        assert clean_memory_store.get_memory(memory_id) is None

    def test_search_memories(self, clean_memory_store):
        """Should search memories by content."""
        clean_memory_store.save_memory({"content": "Python is great", "source_type": "code"})
        clean_memory_store.save_memory({"content": "JavaScript is fast", "source_type": "code"})
        clean_memory_store.save_memory({"content": "I love coffee", "source_type": "other"})

        results = clean_memory_store.search_memories(query="Python")
        assert len(results) >= 1
        assert any("Python" in r["content"] for r in results)

    def test_increment_usage(self, clean_memory_store):
        """Should increment usage count."""
        memory_id = clean_memory_store.save_memory({"content": "Used memory"})
        initial = clean_memory_store.get_memory(memory_id)
        assert initial["usage_count"] == 0

        clean_memory_store.increment_usage(memory_id)
        after = clean_memory_store.get_memory(memory_id)
        assert after["usage_count"] == 1

    def test_memory_stats(self, clean_memory_store):
        """Should return correct memory statistics."""
        clean_memory_store.save_memory({"content": "Stat test 1", "source_type": "test"})
        clean_memory_store.save_memory({"content": "Stat test 2", "source_type": "test"})

        stats = clean_memory_store.get_memory_stats()
        assert stats["total"] >= 2
        assert "by_type" in stats
        assert "avg_confidence" in stats


class TestMemoryStoreSession:
    """Test session storage operations."""

    def test_save_and_get_session_message(self, clean_memory_store):
        """Should save and retrieve session messages."""
        from app.memory import MemoryManager
        from app.memory.events import get_event_bus
        from app.memory.config import MemoryConfig

        mm = MemoryManager.__new__(MemoryManager)
        mm._store = clean_memory_store
        mm._initialized = True
        mm._event_bus = get_event_bus()
        mm._services = {
            'session': mm._services.get('session') if hasattr(mm, '_services') else None,
        }
        # Use the SessionService from MemoryManager's internal services
        if mm._services['session'] is None:
            from app.memory import WorkingMemoryService
            from app.memory.session import SessionManager, ReflectionManager, RetrievalService
            mm._services = {
                'session': SessionManager(clean_memory_store),
                'reflection': ReflectionManager(clean_memory_store),
                'retrieval': RetrievalService(clean_memory_store, get_event_bus()),
                'working': WorkingMemoryService(MemoryConfig(), get_event_bus()),
            }

        session = mm.create_session()
        session_id = session["id"]

        msg_id = mm.save_session_message(session_id, "user", "Hello")
        assert msg_id is not None

        messages = mm.get_session_messages(session_id)
        assert len(messages) >= 1
        assert messages[0]["content"] == "Hello"
        assert messages[0]["role"] == "user"

    def test_list_sessions(self, clean_memory_store):
        """Should list all sessions."""
        from app.memory import MemoryManager
        from app.memory.events import get_event_bus
        from app.memory.config import MemoryConfig

        mm = MemoryManager.__new__(MemoryManager)
        mm._store = clean_memory_store
        mm._initialized = True
        mm._event_bus = get_event_bus()
        mm._services = {
            'session': mm._services.get('session') if hasattr(mm, '_services') else None,
        }
        if mm._services['session'] is None:
            from app.memory import WorkingMemoryService
            from app.memory.session import SessionManager, ReflectionManager, RetrievalService
            mm._services = {
                'session': SessionManager(clean_memory_store),
                'reflection': ReflectionManager(clean_memory_store),
                'retrieval': RetrievalService(clean_memory_store, get_event_bus()),
                'working': WorkingMemoryService(MemoryConfig(), get_event_bus()),
            }

        mm.create_session()
        mm.create_session()

        sessions = mm.list_sessions(limit=10)
        assert len(sessions) >= 2
