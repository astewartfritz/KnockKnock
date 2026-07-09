from __future__ import annotations

import json
import time
from typing import Callable


class LocationUpdateMiddleware:
    """
    Raw ASGI middleware that rate-limits user location updates.
    Reading the body here consumes the original receive channel, so a
    replay receive is passed downstream — otherwise the route handler's
    own body parse fails with "Receive channel has not been made available".
    """

    def __init__(
        self,
        app: Callable,
        rate_limit_per_minute: int = 60,
    ):
        self.app = app
        self._rate_limit = rate_limit_per_minute
        self._last_update: dict[str, float] = {}

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope["path"] != "/api/location/update" or scope["method"] != "POST":
            await self.app(scope, receive, send)
            return

        from starlette.requests import Request
        req = Request(scope, receive=receive)
        body_bytes = await req.body()

        async def replay_receive():
            return {"type": "http.request", "body": body_bytes, "more_body": False}

        try:
            body = json.loads(body_bytes) if body_bytes else {}
        except json.JSONDecodeError:
            body = {}

        user_id = body.get("user_id", "")
        if user_id:
            now = time.time()
            last = self._last_update.get(user_id, 0)
            if now - last < (60.0 / self._rate_limit):
                response = {
                    "type": "http.response.start",
                    "status": 429,
                    "headers": [(b"content-type", b"application/json")],
                }
                await send(response)
                await send({
                    "type": "http.response.body",
                    "body": json.dumps({"detail": "Location updates rate-limited"}).encode(),
                })
                return
            self._last_update[user_id] = now

        await self.app(scope, replay_receive, send)
