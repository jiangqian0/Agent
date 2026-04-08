# backend/app/core/rbac.py
"""Role-based access control (RBAC) utilities."""
import uuid
from enum import Enum

from app.models.user import UserRole


class Resource(str, Enum):
    SESSION = "session"
    MESSAGE = "message"
    TOOL_LOG = "tool_log"
    MEMORY = "memory"
    FILE_CHANGE = "file_change"
    ADMIN = "admin"
    USER = "user"


class Action(str, Enum):
    READ = "read"
    WRITE = "write"
    DELETE = "delete"
    ADMIN = "admin"


# Role → allowed (resource, action) pairs
_ROLE_PERMISSIONS: dict[UserRole, set[tuple[str, str]]] = {
    UserRole.SUPER_ADMIN: {
        (r.value, a.value) for r in Resource for a in Action
    },
    UserRole.ADMIN: {
        (Resource.USER.value, Action.READ.value),
        (Resource.USER.value, Action.WRITE.value),
        (Resource.SESSION.value, Action.READ.value),
        (Resource.SESSION.value, Action.WRITE.value),
        (Resource.SESSION.value, Action.DELETE.value),
        (Resource.MESSAGE.value, Action.READ.value),
        (Resource.MESSAGE.value, Action.WRITE.value),
        (Resource.MESSAGE.value, Action.DELETE.value),
        (Resource.MEMORY.value, Action.READ.value),
        (Resource.MEMORY.value, Action.WRITE.value),
        (Resource.MEMORY.value, Action.DELETE.value),
        (Resource.ADMIN.value, Action.READ.value),
    },
    UserRole.ADVANCED: {
        (Resource.SESSION.value, Action.READ.value),
        (Resource.SESSION.value, Action.WRITE.value),
        (Resource.MESSAGE.value, Action.READ.value),
        (Resource.MESSAGE.value, Action.WRITE.value),
        (Resource.TOOL_LOG.value, Action.READ.value),
        (Resource.MEMORY.value, Action.READ.value),
        (Resource.MEMORY.value, Action.WRITE.value),
    },
    UserRole.STANDARD: {
        (Resource.SESSION.value, Action.READ.value),
        (Resource.SESSION.value, Action.WRITE.value),
        (Resource.MESSAGE.value, Action.READ.value),
        (Resource.MESSAGE.value, Action.WRITE.value),
        (Resource.TOOL_LOG.value, Action.READ.value),
        (Resource.MEMORY.value, Action.READ.value),
    },
    UserRole.VIEWER: {
        (Resource.SESSION.value, Action.READ.value),
        (Resource.MESSAGE.value, Action.READ.value),
    },
}


def has_permission(role: UserRole, resource: str, action: str) -> bool:
    """Check if a role has permission for a resource/action."""
    return (resource, action) in _ROLE_PERMISSIONS.get(role, set())


def require_permission(resource: str, action: str):
    """Decorator to enforce RBAC on an endpoint. Usage in deps.py."""
    def decorator(func):
        func._required_permission = (resource, action)
        return func
    return decorator
