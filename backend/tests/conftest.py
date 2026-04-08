"""
Pytest configuration and shared fixtures for backend tests.
"""
import pytest
import os
import sys
import tempfile
import shutil

# Ensure the app package is importable
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

# Use a temporary database for tests
os.environ.setdefault("DATABASE_URL", "sqlite:///test_memory.db")


@pytest.fixture(scope="session")
def temp_db():
    """Provide a temporary database file for the test session."""
    fd, path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    yield path
    try:
        os.unlink(path)
    except OSError:
        pass


@pytest.fixture
def clean_memory_store(temp_db):
    """Provide a clean MemoryStore instance with a temporary DB."""
    from app.memory.store import MemoryStore
    store = MemoryStore(db_path=temp_db)
    return store


@pytest.fixture
def clean_agent():
    """Provide a fresh Agent instance with mocked LLM client."""
    from app.core.agent import Agent, _agent_instance

    # Reset the singleton for each test
    import app.core.agent
    app.core.agent._agent_instance = None

    agent = Agent()
    # Mock the LLM client so we don't need a real API key
    class MockResponse:
        choices = [type("obj", (object,), {"message": type("obj", (object,), {"content": "Mocked response"})()})()]
    class MockStream:
        def __iter__(self):
            yield type("obj", (object,), {"choices": [type("obj", (object,), {"delta": type("obj", (object,), {"content": "x"})()})()]})()
    class MockClient:
        chat = type("obj", (object,), {
            "completions": type("obj", (object,), {
                "create": lambda **kw: MockResponse() if not kw.get("stream") else MockStream()
            })()
        })()
    agent.client = MockClient()

    yield agent

    # Cleanup
    app.core.agent._agent_instance = None


@pytest.fixture
def sample_session_messages():
    """Sample messages for testing session operations."""
    return [
        {"role": "user", "content": "你好，帮我写一个 Python 函数"},
        {"role": "assistant", "content": "好的，我来帮你写。"},
        {"role": "user", "content": "函数需要计算斐波那契数列"},
    ]
