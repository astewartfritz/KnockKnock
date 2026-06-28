from __future__ import annotations

import time
from typing import Callable

from fastapi import Request


class LocationUpdateMiddleware:
    """
    FastAPI middleware that captures user location updates.
    Attaches parsed location to request.state if valid.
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
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        from starlette.requests import Request
        req = Request(scope)

        if req.url.path == "/api/location/update" and req.method == "POST":
            body = await req.json()
            user_id = body.get("user_id", "")
            lat = body.get("lat")
            lng = body.get("lng")

            if user_id and lat is not None and lng is not None:
                # Rate limit check
                now = time.time()
                last = self._last_update.get(user_id, 0)
                if now - last < (60.0 / self._rate_limit):
                    scope["state"] = {"location": None, "rate_limited": True}
                    await self.app(scope, receive, send)
                    return

                self._last_update[user_id] = now
                scope["state"] = {
                    "location": {"lat": lat, "lng": lng, "user_id": user_id},
                    "rate_limited": False,
                }
                await self.app(scope, receive, send)
                return

        scope["state"] = scope.get("state", {})
        scope["state"]["location"] = None
        await self.app(scope, receive, send)
