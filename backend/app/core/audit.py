# backend/app/core/audit.py
"""Audit logging for security-relevant actions."""
import logging
import uuid
from datetime import datetime
from typing import Any, Dict, Optional

from fastapi import Request

logger = logging.getLogger("audit")


class AuditLogger:
    """Simple audit logger that writes structured events."""

    def log(
        self,
        user_id: uuid.UUID,
        action: str,
        resource: str,
        resource_id: Optional[str] = None,
        detail: Optional[Dict[str, Any]] = None,
        request: Optional[Request] = None,
        session_id: Optional[uuid.UUID] = None,
    ) -> None:
        """Log an audit event."""
        ip = request.client.host if request and request.client else None
        logger.info(
            "AUDIT | user=%s | action=%s | resource=%s | id=%s | ip=%s | detail=%s",
            str(user_id),
            action,
            resource,
            resource_id or "",
            ip,
            detail or {},
        )

    async def alog(
        self,
        user_id: uuid.UUID,
        action: str,
        resource: str,
        resource_id: Optional[str] = None,
        detail: Optional[Dict[str, Any]] = None,
        request: Optional[Request] = None,
        session_id: Optional[uuid.UUID] = None,
    ) -> None:
        """Async version of log()."""
        self.log(user_id, action, resource, resource_id, detail, request, session_id)

    async def get_logs(
        self,
        filters: Dict[str, Any],
        skip: int = 0,
        limit: int = 50,
    ) -> list:
        """Return audit log records matching filters (sync in-memory for now)."""
        # In-memory log store — replace with async DB query in production
        return []


audit_logger = AuditLogger()
