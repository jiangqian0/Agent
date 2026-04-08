"""
Tests for FastAPI endpoints.
"""
import pytest
from fastapi.testclient import TestClient
from unittest.mock import patch, MagicMock


@pytest.fixture(scope="module")
def client():
    """Create a test client for the FastAPI app."""
    # Import here to avoid early initialization issues
    import sys
    import os
    sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

    # Mock the LLM client before importing the app
    mock_client = MagicMock()
    mock_response = MagicMock()
    mock_response.choices = [MagicMock(message=MagicMock(content="Mocked"))]
    mock_client.chat.completions.create.return_value = mock_response

    with patch("app.core.agent.Agent._init_llm_client", lambda self: setattr(self, "client", mock_client)):
        from app.main import app
        yield TestClient(app)


class TestHealthEndpoints:
    """Test health and root endpoints."""

    def test_root_endpoint(self, client):
        """Root endpoint should return app info."""
        response = client.get("/")
        assert response.status_code == 200
        data = response.json()
        assert "app" in data
        assert "version" in data
        assert data["status"] == "running"

    def test_health_endpoint(self, client):
        """Health endpoint should return healthy status."""
        response = client.get("/health")
        assert response.status_code == 200
        assert response.json()["status"] == "healthy"


class TestPersonaEndpoint:
    """Test the persona endpoint."""

    def test_get_persona(self, client):
        """Persona endpoint should return SOUL/USER files."""
        response = client.get("/api/persona")
        assert response.status_code == 200
        data = response.json()
        assert "soul" in data
        assert "userProfile" in data
        assert "userExperience" in data


class TestToolLogEndpoints:
    """Test tool log management endpoints."""

    def test_get_tool_log(self, client):
        """GET /api/tool-log should return logs array."""
        response = client.get("/api/tool-log")
        assert response.status_code == 200
        data = response.json()
        assert "logs" in data
        assert isinstance(data["logs"], list)

    def test_clear_tool_log(self, client):
        """DELETE /api/tool-log should clear logs."""
        response = client.delete("/api/tool-log")
        assert response.status_code == 200
        assert response.json()["status"] == "success"


class TestToolWaitingEndpoints:
    """Test tool waiting/confirm flow endpoints."""

    def test_get_tool_waiting(self, client):
        """GET /api/tool-waiting should return confirm status."""
        response = client.post("/api/tool-waiting")
        assert response.status_code == 200
        data = response.json()
        assert "waiting" in data
        assert "pending" in data


class TestExecuteToolEndpoint:
    """Test direct tool execution endpoint."""

    def test_execute_tool_skip(self, client):
        """Skipping tool execution should return skipped status."""
        response = client.post(
            "/api/execute-tool",
            params={"tool": "command", "instruction": "echo hello", "approved": False}
        )
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "skipped"


class TestHookLogEndpoint:
    """Test hook logging endpoint."""

    def test_get_hook_log(self, client):
        """GET /api/hook-log should return registered hooks."""
        response = client.get("/api/hook-log")
        assert response.status_code == 200
        data = response.json()
        assert "hooks" in data


class TestUploadEndpoint:
    """Test file upload endpoint."""

    def test_upload_file(self, client):
        """POST /api/upload should upload a file."""
        import io
        file_content = b"Hello, this is a test file."
        response = client.post(
            "/api/upload",
            files={"file": ("test.txt", io.BytesIO(file_content), "text/plain")}
        )
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True
        assert "path" in data
