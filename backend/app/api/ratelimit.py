"""Per-IP request limits for the API, kept in memory.

The API runs as a single process, so a window per (rule, IP) in a dict is enough and costs nothing
per request; a restart forgets the counters, which only ever errs on the side of letting through.

The client IP is the one uvicorn resolved from X-Forwarded-For (--proxy-headers). Caddy discards
any X-Forwarded-For sent by a visitor and writes the real one, so it cannot be spoofed from the
internet. Requests from private or loopback addresses (anything not global) are the site's own server rendering and the
healthcheck: they skip the general limit (they serve every visitor at once) but not the strict
limits on login and the public POST routes, which only browsers call.
"""

import ipaddress
import math
import time
from collections import deque
from collections.abc import Callable
from dataclasses import dataclass

from starlette.types import ASGIApp, Receive, Scope, Send

API_PREFIX = "/api/v1"
MESSAGE = "Demasiadas solicitudes. Inténtalo más tarde."
MAX_TRACKED = 50_000  # Bounds memory if someone rotates through many addresses.


@dataclass(frozen=True)
class Rule:
    name: str
    limit: int
    window: float  # Seconds.
    applies: Callable[[str, str], bool]  # (method, path) -> bool
    internal_exempt: bool = False


def _post(path: str) -> Callable[[str, str], bool]:
    return lambda method, request_path: method == "POST" and request_path.rstrip("/") == path


RULES: tuple[Rule, ...] = (
    # Login: the per-email lockout stops guessing one account; this stops spraying many accounts
    # and burning the CPU on Argon2 from one address.
    Rule("login-minute", 10, 60, _post(f"{API_PREFIX}/admin/auth/login")),
    Rule("login-hour", 30, 3600, _post(f"{API_PREFIX}/admin/auth/login")),
    # Second login step: the pending session and the per-email lockout already stop guessing;
    # this keeps one address from hammering it.
    Rule(
        "mfa-minute",
        10,
        60,
        lambda method, path: method == "POST" and path.startswith(f"{API_PREFIX}/admin/auth/mfa/"),
    ),
    # Public writes: WhatsApp click counts and "Mi selección".
    Rule("events", 30, 60, _post(f"{API_PREFIX}/events")),
    Rule("selection", 30, 60, _post(f"{API_PREFIX}/selection/consult")),
    # Everything else: generous for a person browsing, low for a scraper or a flood.
    Rule("api", 300, 60, lambda _method, path: path.startswith(API_PREFIX), internal_exempt=True),
)


def is_internal(host: str | None) -> bool:
    """Anything not routable on the internet (private, loopback, reserved) or not an IP at all."""
    if not host:
        return True
    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        return True
    return not address.is_global


class RateLimiter:
    def __init__(self, rules: tuple[Rule, ...] = RULES, clock: Callable[[], float] = time.monotonic):
        self.rules = rules
        self.clock = clock
        self.hits: dict[tuple[str, str], deque[float]] = {}

    def retry_after(self, method: str, path: str, host: str | None) -> int:
        """0 if the request may go on (and is counted), else the seconds to wait."""
        now = self.clock()
        internal = is_internal(host)
        matched = [
            rule
            for rule in self.rules
            if rule.applies(method, path) and not (internal and rule.internal_exempt)
        ]
        wait = 0.0
        for rule in matched:
            window = self.hits.get((rule.name, host or ""))
            if window is None:
                continue
            while window and window[0] <= now - rule.window:
                window.popleft()
            if len(window) >= rule.limit:
                wait = max(wait, window[0] + rule.window - now)
        if wait:
            return max(1, math.ceil(wait))
        if len(self.hits) > MAX_TRACKED:
            self._prune(now)
        for rule in matched:
            self.hits.setdefault((rule.name, host or ""), deque()).append(now)
        return 0

    def _prune(self, now: float) -> None:
        longest = max(rule.window for rule in self.rules)
        for key in [key for key, window in self.hits.items() if not window or window[-1] <= now - longest]:
            del self.hits[key]
        if len(self.hits) > MAX_TRACKED:
            self.hits.clear()


class RateLimitMiddleware:
    def __init__(self, app: ASGIApp, limiter: RateLimiter | None = None) -> None:
        self.app = app
        self.limiter = limiter or RateLimiter()

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        client = scope.get("client")
        host = client[0] if client else None
        wait = self.limiter.retry_after(scope["method"], scope.get("path", ""), host)
        if not wait:
            await self.app(scope, receive, send)
            return
        body = ('{"error":{"code":"too_many_requests","message":"' + MESSAGE + '"}}').encode()
        await send(
            {
                "type": "http.response.start",
                "status": 429,
                "headers": [
                    (b"content-type", b"application/json"),
                    (b"content-length", str(len(body)).encode()),
                    (b"retry-after", str(wait).encode()),
                    (b"cache-control", b"no-store"),
                ],
            }
        )
        await send({"type": "http.response.body", "body": body})
