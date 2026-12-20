"""Small fixed-window rate limiter (per client IP and route group).

State is in-process memory: it protects a single instance. Deployments that run several
backend instances should put a shared limiter (for example at the reverse proxy) in front.
"""

from __future__ import annotations

import threading
import time
from typing import Dict, Tuple

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse

AUTH_PATHS = ("/api/auth/login", "/api/auth/register", "/api/auth/forgot-password", "/api/auth/reset-password")


class FixedWindowLimiter:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._hits: Dict[Tuple[str, str, int], int] = {}

    def hit(self, client: str, group: str, limit: int, window_s: int = 60, now: float | None = None) -> bool:
        """Record a request; return True if it is allowed."""
        t = int((now if now is not None else time.time()) // window_s)
        key = (client, group, t)
        with self._lock:
            if len(self._hits) > 50_000:  # drop old windows
                self._hits = {k: v for k, v in self._hits.items() if k[2] >= t - 1}
            count = self._hits.get(key, 0) + 1
            self._hits[key] = count
        return count <= limit


class RateLimitMiddleware(BaseHTTPMiddleware):
    def __init__(self, app, *, enabled: bool, default_per_minute: int, auth_per_minute: int) -> None:
        super().__init__(app)
        self.enabled = enabled
        self.default = default_per_minute
        self.auth = auth_per_minute
        self.limiter = FixedWindowLimiter()

    async def dispatch(self, request: Request, call_next):
        if not self.enabled or request.method == "OPTIONS" or request.url.path == "/health":
            return await call_next(request)
        client = request.client.host if request.client else "unknown"
        is_auth = request.url.path.startswith(AUTH_PATHS)
        group, limit = ("auth", self.auth) if is_auth else ("api", self.default)
        if not self.limiter.hit(client, group, limit):
            return JSONResponse(
                status_code=429,
                content={"detail": "Too many requests. Please wait a minute and try again."},
                headers={"Retry-After": "60"},
            )
        return await call_next(request)
