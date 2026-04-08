# backend/app/api/websocket.py
"""WebSocket endpoint for real-time agent streaming."""
import json
import uuid
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, WebSocket, WebSocketDisconnect
from jose import JWTError, jwt

from app.core.config import get_settings
from app.api.deps import get_optional_current_user

settings = get_settings()
router = APIRouter(tags=["websocket"])


class ConnectionManager:
    """Manages active WebSocket connections per session."""

    def __init__(self):
        self.active_connections: dict[uuid.UUID, list[WebSocket]] = {}

    async def connect(self, session_id: uuid.UUID, websocket: WebSocket):
        await websocket.accept()
        if session_id not in self.active_connections:
            self.active_connections[session_id] = []
        self.active_connections[session_id].append(websocket)

    def disconnect(self, session_id: uuid.UUID, websocket: WebSocket):
        if session_id in self.active_connections:
            if websocket in self.active_connections[session_id]:
                self.active_connections[session_id].remove(websocket)
            if not self.active_connections[session_id]:
                del self.active_connections[session_id]

    async def send_event(self, session_id: uuid.UUID, event: dict):
        if session_id in self.active_connections:
            dead = []
            for ws in self.active_connections[session_id]:
                try:
                    await ws.send_json(event)
                except Exception:
                    dead.append(ws)
            for ws in dead:
                self.disconnect(session_id, ws)


manager = ConnectionManager()


def verify_ws_token(token: str) -> dict:
    """Verify a JWT token from WebSocket query param."""
    from app.core.security import verify_token as _verify
    return _verify(token)


@router.websocket("/ws/{session_id}")
async def websocket_endpoint(
    websocket: WebSocket,
    session_id: str,
    token: Optional[str] = Query(None),
):
    """
    WebSocket endpoint for real-time agent communication.
    Authenticate via `token` query param (JWT).
    Send JSON messages: {"type": "chat", "message": "..."}
    Receive JSON events: {"type": "...", "content": "...", "data": {...}}
    """
    if not token:
        await websocket.close(code=4001, reason="Missing token")
        return

    try:
        payload = verify_ws_token(token)
    except Exception:
        await websocket.close(code=4001, reason="Invalid token")
        return

    user_id_str = payload.get("sub")
    if not user_id_str:
        await websocket.close(code=4001, reason="Invalid token payload")
        return

    try:
        sid = uuid.UUID(user_id_str)
    except ValueError:
        await websocket.close(code=4001, reason="Invalid user ID")
        return

    session_uuid = uuid.UUID(session_id) if isinstance(session_id, str) else session_id
    await manager.connect(session_uuid, websocket)

    try:
        while True:
            raw = await websocket.receive_text()
            try:
                msg = json.loads(raw)
            except json.JSONDecodeError:
                await websocket.send_json({"type": "error", "content": "Invalid JSON"})
                continue

            msg_type = msg.get("type")
            if msg_type == "chat":
                message_text = msg.get("message", "")
                if not message_text:
                    await websocket.send_json({"type": "error", "content": "Empty message"})
                    continue

                from app.core.agent import get_agent

                agent = get_agent()
                if session_id and session_id != agent.current_session_id:
                    agent.switch_session(session_id)

                for chunk in agent.run_stream(message_text):
                    if chunk:
                        try:
                            data = json.loads(chunk)
                            await websocket.send_json(data)
                        except json.JSONDecodeError:
                            await websocket.send_json({"type": "raw", "content": chunk})

    except WebSocketDisconnect:
        manager.disconnect(session_uuid, websocket)
    except Exception:
        manager.disconnect(session_uuid, websocket)
