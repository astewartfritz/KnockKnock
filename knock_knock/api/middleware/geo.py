from __future__ import annotations

import hashlib
import json
import time
from typing import Callable


class LocationUpdateMiddleware:
    """
    Rate-limits location updates per caller.

    Keys off the bearer token in the request headers rather than a user_id in
    the JSON body. Reading the body here meant consuming the ASGI receive
    channel and replaying it downstream just to identify the caller; the header
    carries the same identity and costs nothing to read.
    """

    def __init__(
        self,
        app: Callable,
        rate_limit_per_minute: int = 60,
    ):
        self.app = app
        self._rate_limit = rate_limit_per_minute
        self._last_update: dict[str, float] = {}

    def _caller_key(self, scope) -> str:
        for name, value in scope.get("headers", []):
            if name == b"authorization":
                return hashlib.sha256(value).hexdigest()[:16]
        client = scope.get("client")
        return client[0] if client else "anonymous"

    async def __call__(self, scope, receive, send):
        if (
            scope["type"] != "http"
            or scope["path"] != "/api/location/update"
            or scope["method"] != "POST"
        ):
            await self.app(scope, receive, send)
            return

        key = self._caller_key(scope)
        now = time.time()
        last = self._last_update.get(key, 0)
        if now - last < (60.0 / self._rate_limit):
            await send({
                "type": "http.response.start",
                "status": 429,
                "headers": [(b"content-type", b"application/json")],
            })
            await send({
                "type": "http.response.body",
                "body": json.dumps({"detail": "Location updates rate-limited"}).encode(),
            })
            return

        self._last_update[key] = now
        await self.app(scope, receive, send)
