# backend/app/api/endpoints/admin.py
"""Admin management endpoints — user list, stats, audit logs."""
import csv
import io
import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from app.api.deps import get_audit_logger, get_current_admin_user
from app.core.audit import AuditLogger


router = APIRouter(prefix="/admin", tags=["admin"])


# ── Schemas ──────────────────────────────────────────────────────────────────────

class UserResponse(BaseModel):
    id: str
    username: str
    email: str
    full_name: Optional[str] = None
    role: str = "standard"
    is_active: bool = True
    createdAt: Optional[str] = None


class UserListResponse(BaseModel):
    users: List[UserResponse]
    total: int
    page: int
    page_size: int


class SystemStats(BaseModel):
    total_users: int
    total_sessions: int
    total_messages: int
    total_tokens: int
    total_cost_usd: float
    active_sessions_today: int


class AuditLogResponse(BaseModel):
    id: str
    user_id: Optional[str]
    session_id: Optional[str]
    action: str
    resource: str
    resource_id: Optional[str]
    ip_address: Optional[str]
    created_at: str


# ── In-memory user store (mirrors app/api/auth.py) ─────────────────────────────

_users_db: dict[str, dict] = {
    "admin": {
        "id": "00000000-0000-0000-0000-000000000001",
        "username": "admin",
        "email": "admin@example.com",
        "hashed_password": "$2b$12$fHhFSyIW.KhYEhygwmnkge2tL/Te0Da/vHXNqpHocxv.dFOT5lqyS",
        "full_name": "Admin User",
        "role": "super_admin",
        "is_active": True,
    },
}


def _list_users_memory(page: int, page_size: int) -> tuple[list[dict], int]:
    all_users = list(_users_db.values())
    total = len(all_users)
    start = (page - 1) * page_size
    return all_users[start : start + page_size], total


def _get_user_memory(user_id: str) -> Optional[dict]:
    for u in _users_db.values():
        if u["id"] == user_id:
            return u
    return None


# ── Endpoints ──────────────────────────────────────────────────────────────────

@router.get("/users", response_model=UserListResponse)
async def list_users(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    current_user: dict = Depends(get_current_admin_user),
):
    """List all users with pagination (admin only)."""
    users, total = _list_users_memory(page, page_size)
    return UserListResponse(
        users=[
            UserResponse(
                id=u["id"],
                username=u["username"],
                email=u["email"],
                full_name=u.get("full_name"),
                role=u.get("role", "standard"),
                is_active=u.get("is_active", True),
                createdAt=None,
            )
            for u in users
        ],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get("/users/{user_id}", response_model=UserResponse)
async def get_user(
    user_id: str,
    current_user: dict = Depends(get_current_admin_user),
):
    """Get a specific user by ID (admin only)."""
    user = _get_user_memory(user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    return UserResponse(
        id=user["id"],
        username=user["username"],
        email=user["email"],
        full_name=user.get("full_name"),
        role=user.get("role", "standard"),
        is_active=user.get("is_active", True),
        createdAt=None,
    )


@router.put("/users/{user_id}", response_model=UserResponse)
async def update_user(
    user_id: str,
    user_update: dict,
    request: Request,
    current_user: dict = Depends(get_current_admin_user),
    audit_logger: AuditLogger = Depends(get_audit_logger),
):
    """Update a user role / active status (admin only)."""
    if user_id == current_user["id"]:
        raise HTTPException(status_code=400, detail="Cannot update your own account via this endpoint")

    user = _get_user_memory(user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    if "role" in user_update:
        user["role"] = user_update["role"]
    if "is_active" in user_update:
        user["is_active"] = user_update["is_active"]

    try:
        await audit_logger.alog(
            user_id=uuid.UUID(current_user["id"]),
            action="admin.update_user",
            resource="user",
            resource_id=user_id,
            request=request,
        )
    except Exception:
        pass

    return UserResponse(
        id=user["id"],
        username=user["username"],
        email=user["email"],
        full_name=user.get("full_name"),
        role=user.get("role", "standard"),
        is_active=user.get("is_active", True),
        createdAt=None,
    )


@router.delete("/users/{user_id}", status_code=204)
async def delete_user(
    user_id: str,
    request: Request,
    current_user: dict = Depends(get_current_admin_user),
    audit_logger: AuditLogger = Depends(get_audit_logger),
):
    """Delete a user (admin only). Super admin can delete anyone."""
    if user_id == current_user["id"]:
        raise HTTPException(status_code=400, detail="Cannot delete yourself")

    for username, u in list(_users_db.items()):
        if u["id"] == user_id:
            del _users_db[username]
            try:
                await audit_logger.alog(
                    user_id=uuid.UUID(current_user["id"]),
                    action="admin.delete_user",
                    resource="user",
                    resource_id=user_id,
                    request=request,
                )
            except Exception:
                pass
            return
    raise HTTPException(status_code=404, detail="User not found")


@router.get("/stats", response_model=SystemStats)
async def get_system_stats(
    current_user: dict = Depends(get_current_admin_user),
):
    """Get system-wide statistics (admin only)."""
    return SystemStats(
        total_users=len(_users_db),
        total_sessions=0,
        total_messages=0,
        total_tokens=0,
        total_cost_usd=0.0,
        active_sessions_today=0,
    )


@router.get("/audit-logs", response_model=List[AuditLogResponse])
async def get_audit_logs(
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
    action: Optional[str] = None,
    resource: Optional[str] = None,
    current_user: dict = Depends(get_current_admin_user),
    audit_logger: AuditLogger = Depends(get_audit_logger),
):
    """Get paginated audit logs (admin only)."""
    logs = await audit_logger.get_logs(
        {"action": action, "resource": resource}, skip=(page - 1) * page_size, limit=page_size
    )
    return [
        AuditLogResponse(
            id=str(log.get("id", "")),
            user_id=str(log.get("user_id", "")) if log.get("user_id") else None,
            session_id=str(log.get("session_id", "")) if log.get("session_id") else None,
            action=log.get("action", ""),
            resource=log.get("resource", ""),
            resource_id=log.get("resource_id"),
            ip_address=log.get("ip_address"),
            created_at=log.get("created_at", ""),
        )
        for log in logs
    ]


@router.get("/audit-logs/export")
async def export_audit_logs(
    action: Optional[str] = None,
    resource: Optional[str] = None,
    current_user: dict = Depends(get_current_admin_user),
    audit_logger: AuditLogger = Depends(get_audit_logger),
):
    """Export audit logs as CSV (admin only)."""
    logs = await audit_logger.get_logs({"action": action, "resource": resource}, skip=0, limit=10000)

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["id", "user_id", "session_id", "action", "resource", "resource_id", "ip_address", "created_at"])
    for log in logs:
        writer.writerow([
            str(log.get("id", "")),
            str(log.get("user_id", "")) if log.get("user_id") else "",
            str(log.get("session_id", "")) if log.get("session_id") else "",
            log.get("action", ""),
            log.get("resource", ""),
            log.get("resource_id", ""),
            log.get("ip_address", ""),
            log.get("created_at", ""),
        ])

    output.seek(0)
    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=audit_logs.csv"},
    )
