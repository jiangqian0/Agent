# backend/app/api/deps.py
"""Dependency injection for API endpoints."""
import uuid
from typing import Generator, Optional

from fastapi import Depends, HTTPException, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.audit import AuditLogger, audit_logger
from app.core.security import verify_token
from app.db.session import get_db

__all__ = [
    "get_db",
    "get_current_user",
    "get_current_active_user",
    "get_current_admin_user",
    "get_audit_logger",
    "get_optional_current_user",
]


# In-memory user store — mirrors app/api/auth.py
_users_db: dict[str, dict] = {
    "admin": {
        "id": "00000000-0000-0000-0000-000000000001",
        "username": "admin",
        "email": "admin@example.com",
        "hashed_password": "",
        "full_name": "Admin User",
        "role": "super_admin",
        "is_active": True,
    },
}


def _get_user_by_id(user_id: str) -> Optional[dict]:
    for u in _users_db.values():
        if u["id"] == user_id:
            return u
    return None


async def get_current_user(
    request: Request,
    token: str = Depends(lambda: None),  # placeholder, overridden below
) -> dict:
    """Get current authenticated user from JWT token.

    Usage: current_user: dict = Depends(get_current_user)
    """
    auth_header = request.headers.get("Authorization", "")
    if not auth_header.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Not authenticated", headers={"WWW-Authenticate": "Bearer"})
    token_str = auth_header[7:]
    try:
        payload = verify_token(token_str)
        user_id = payload.get("sub")
        if not user_id:
            raise HTTPException(status_code=401, detail="Invalid token payload")
        user = _get_user_by_id(user_id)
        if not user:
            raise HTTPException(status_code=404, detail="User not found")
        return user
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(status_code=401, detail="Invalid or expired token")


async def get_current_active_user(
    current_user: dict = Depends(get_current_user),
) -> dict:
    """Require user to be active."""
    if not current_user.get("is_active"):
        raise HTTPException(status_code=403, detail="Inactive user")
    return current_user


async def get_current_admin_user(
    current_user: dict = Depends(get_current_active_user),
) -> dict:
    """Require user to have admin role."""
    if current_user.get("role") not in ("admin", "super_admin"):
        raise HTTPException(status_code=403, detail="Admin access required")
    return current_user


def get_audit_logger() -> AuditLogger:
    """Get the audit logger instance."""
    return audit_logger


async def get_optional_current_user(
    request: Request,
) -> Optional[dict]:
    """Get current user if authenticated, otherwise None."""
    auth_header = request.headers.get("Authorization", "")
    if not auth_header.startswith("Bearer "):
        return None
    token_str = auth_header[7:]
    try:
        payload = verify_token(token_str)
        user_id = payload.get("sub")
        if user_id:
            return _get_user_by_id(user_id)
    except Exception:
        pass
    return None
