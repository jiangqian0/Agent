# backend/app/api/endpoints/__init__.py
"""Re-export API routers from flat api/ module under endpoint names."""
from app.api.chat import router as agent
from app.api.sessions import router as sessions
from app.api.auth import router as auth
from app.api.websocket import router as websocket
from app.api.skills import router as skills
from app.api.memory import router as memory
from app.api.mcp import router as mcp
from app.api.endpoints.admin import router as admin


__all__ = ["auth", "agent", "sessions", "websocket", "admin", "skills", "memory", "mcp"]
