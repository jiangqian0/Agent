# backend/app/middlewares/rate_limit.py
"""Rate limiting middleware using slowapi."""
from slowapi import Limiter
from slowapi.util import get_remote_address

limiter = Limiter(key_func=get_remote_address)


class RateLimitMiddleware:
    """Placeholder — slowapi applies limits via decorator, not a traditional middleware."""

    def __init__(self, app):
        self.app = app

    def __call__(self, scope):
        # slowapi works via FastAPI's exception handler, not via this class
        return self.app(scope)
