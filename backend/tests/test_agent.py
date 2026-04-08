"""
Tests for the core Agent class.
"""
import pytest
from unittest.mock import MagicMock, patch


class TestAgentInit:
    """Test Agent initialization."""

    def test_agent_singleton(self, clean_agent):
        """Agent should be a proper singleton."""
        from app.core.agent import get_agent
        agent1 = get_agent()
        agent2 = get_agent()
        assert agent1 is agent2

    def test_agent_has_required_attributes(self, clean_agent):
        """Agent should have all required attributes after init."""
        assert hasattr(clean_agent, "name")
        assert hasattr(clean_agent, "model")
        assert hasattr(clean_agent, "memory")
        assert hasattr(clean_agent, "tool_log")
        assert hasattr(clean_agent, "file_changes")
        assert hasattr(clean_agent, "config")

    def test_agent_interrupt_state(self, clean_agent):
        """Interrupt flag should work correctly."""
        assert not clean_agent._interrupted
        clean_agent.interrupt()
        assert clean_agent._interrupted
        clean_agent.reset_interrupt()
        assert not clean_agent._interrupted


class TestAgentToolExecution:
    """Test tool execution logic."""

    def test_log_tool_appends_to_log(self, clean_agent):
        """log_tool should append entries to tool_log."""
        initial_count = len(clean_agent.tool_log)
        clean_agent.log_tool("test-tool", "test instruction", "test result", True)
        assert len(clean_agent.tool_log) == initial_count + 1
        last = clean_agent.tool_log[-1]
        assert last["tool"] == "test-tool"
        assert last["success"] is True

    def test_log_tool_truncates_long_results(self, clean_agent):
        """Long results should be truncated in tool log."""
        long_result = "x" * 1000
        clean_agent.log_tool("tool", "inst", long_result, True)
        assert len(clean_agent.tool_log[-1]["result"]) <= 503  # 500 + "..."

    def test_clear_tool_log(self, clean_agent):
        """clear_tool_log should empty the log."""
        clean_agent.log_tool("t1", "i1", "r1", True)
        clean_agent.log_tool("t2", "i2", "r2", True)
        assert len(clean_agent.tool_log) >= 2
        clean_agent.clear_tool_log()
        assert len(clean_agent.tool_log) == 0

    def test_get_file_changes(self, clean_agent):
        """get_file_changes should return file_changes list."""
        changes = clean_agent.get_file_changes()
        assert isinstance(changes, list)


class TestAgentDangerousDetection:
    """Test dangerous operation detection."""

    def test_is_dangerous_operation_true(self, clean_agent):
        """Should detect dangerous patterns."""
        # Multi-word patterns (all words must be present)
        assert clean_agent._is_dangerous_operation("command", "rm -rf /tmp/test")
        assert clean_agent._is_dangerous_operation("command", "drop table users")
        # Single dangerous tool names
        assert clean_agent._is_dangerous_operation("command", "format X:")

    def test_is_dangerous_operation_false(self, clean_agent):
        """Should not flag safe operations."""
        assert not clean_agent._is_dangerous_operation("command", "ls -la")
        assert not clean_agent._is_dangerous_operation("command", "echo hello")
        assert not clean_agent._is_dangerous_operation("web-search", "search query")


class TestAgentReflection:
    """Test the reflection mechanism."""

    def test_reflect_success(self, clean_agent):
        """Successful results should be reflected positively."""
        result = clean_agent._reflect(
            "Write hello",
            "I'll use file-write",
            "file-write: /tmp/test.txt|hello",
            "[成功] 文件已保存"
        )
        assert result["is_success"] is True
        assert result["confidence_boost"] == 0.1

    def test_reflect_failure(self, clean_agent):
        """Failed results should be reflected negatively."""
        result = clean_agent._reflect(
            "Write hello",
            "I'll use file-write",
            "file-write",
            "[错误] Permission denied"
        )
        assert result["is_success"] is False
        assert result["confidence_boost"] == -0.1

    def test_reflect_uncertain(self, clean_agent):
        """Ambiguous results should have zero confidence boost."""
        result = clean_agent._reflect(
            "Write hello",
            "I'll use file-write",
            "file-write",
            "something happened"
        )
        assert result["confidence_boost"] == 0


class TestAgentSession:
    """Test session management."""

    def test_switch_session_invalid_id(self, clean_agent):
        """Switching to non-existent session should return False."""
        result = clean_agent.switch_session("non-existent-id-12345")
        assert result is False

    def test_current_session_id_property(self, clean_agent):
        """current_session_id should reflect current session."""
        assert clean_agent.current_session_id is not None
        assert isinstance(clean_agent.current_session_id, str)
