"""Per-IP limits, docs closed in production and the page cap."""

import logging

from fastapi.testclient import TestClient

from app.api.ratelimit import MAX_TRACKED, RULES, RateLimiter, is_internal
from app.main import create_app
from tests.admin_helpers import BASE, ORIGIN

VISITOR = ("187.190.1.7", 40000)
OTHER = ("201.141.2.9", 40000)


class Clock:
    def __init__(self) -> None:
        self.now = 1000.0

    def __call__(self) -> float:
        return self.now


def visitor_client(make_settings, client=VISITOR, **overrides) -> TestClient:
    return TestClient(
        create_app(make_settings(**overrides)),
        base_url="https://testserver",
        raise_server_exceptions=False,
        client=client,
    )


def test_internal_addresses():
    for host in ("127.0.0.1", "172.18.0.12", "10.0.0.3", "::1", "203.0.113.7", "testclient", None):
        assert is_internal(host), host
    for host in ("187.190.1.7", "189.130.144.60", "2001:4860::1"):
        assert not is_internal(host), host


def test_window_blocks_then_releases():
    clock = Clock()
    limiter = RateLimiter(clock=clock)
    for _ in range(30):
        assert limiter.retry_after("POST", "/api/v1/events", "187.190.1.7") == 0
    wait = limiter.retry_after("POST", "/api/v1/events", "187.190.1.7")
    assert 1 <= wait <= 60
    # Another address has its own window.
    assert limiter.retry_after("POST", "/api/v1/events", "201.141.2.9") == 0
    clock.now += 61
    assert limiter.retry_after("POST", "/api/v1/events", "187.190.1.7") == 0


def test_internal_traffic_skips_the_general_limit_but_not_login():
    limiter = RateLimiter(clock=Clock())
    for _ in range(1000):
        assert limiter.retry_after("GET", "/api/v1/products", "172.18.0.12") == 0
    for _ in range(10):
        assert limiter.retry_after("POST", "/api/v1/admin/auth/login", "172.18.0.12") == 0
    assert limiter.retry_after("POST", "/api/v1/admin/auth/login", "172.18.0.12") > 0


def test_rejected_requests_do_not_extend_the_block():
    clock = Clock()
    limiter = RateLimiter(clock=clock)
    for _ in range(10):
        limiter.retry_after("POST", "/api/v1/admin/auth/login", "187.190.1.7")
    for _ in range(50):
        assert limiter.retry_after("POST", "/api/v1/admin/auth/login", "187.190.1.7") > 0
    clock.now += 61
    assert limiter.retry_after("POST", "/api/v1/admin/auth/login", "187.190.1.7") == 0


def test_memory_is_bounded():
    clock = Clock()
    limiter = RateLimiter(clock=clock)
    for i in range(MAX_TRACKED + 10):
        limiter.retry_after("GET", "/api/v1/brands", f"187.{i // 65536 % 256}.{i // 256 % 256}.{i % 256}")
        if i % 5000 == 0:
            clock.now += 3601  # Old windows become prunable.
    assert len(limiter.hits) <= MAX_TRACKED + 1


def test_login_is_limited_per_ip(make_settings, caplog):
    client = visitor_client(make_settings)
    body = {"email": "nadie@eleven.example", "password": "x"}
    with caplog.at_level(logging.WARNING, logger="uvicorn.error"):
        codes = [
            client.post(f"{BASE}/auth/login", json={**body, "email": f"n{i}@eleven.example"}, headers=ORIGIN).status_code
            for i in range(11)
        ]
    # Different emails, so the per-email lockout never fires: only the IP limit stops the 11th.
    assert codes[:10] == [401] * 10
    assert codes[10] == 429
    assert "ip=187.190.1.7" in caplog.text
    assert "nadie@" not in caplog.text and "n0@" not in caplog.text
    blocked = client.post(f"{BASE}/auth/login", json=body, headers=ORIGIN)
    assert blocked.status_code == 429
    assert int(blocked.headers["retry-after"]) >= 1
    assert blocked.json()["error"]["code"] == "too_many_requests"
    other = visitor_client(make_settings, client=OTHER)
    assert other.post(f"{BASE}/auth/login", json=body, headers=ORIGIN).status_code == 401


def test_public_writes_and_reads_are_limited(make_settings):
    client = visitor_client(make_settings)
    event = {"type": "whatsapp_click", "product_slug": "no-existe"}
    codes = [client.post("/api/v1/events", json=event).status_code for _ in range(31)]
    assert codes[:30] == [404] * 30 and codes[30] == 429
    general = next(rule for rule in RULES if rule.name == "api")
    codes = [client.get("/api/v1/health").status_code for _ in range(general.limit)]
    # The events above also count toward the general limit.
    assert 429 in codes


def test_kill_switch(make_settings):
    client = visitor_client(make_settings, rate_limits_enabled=False)
    event = {"type": "whatsapp_click", "product_slug": "no-existe"}
    assert all(client.post("/api/v1/events", json=event).status_code == 404 for _ in range(40))


def test_docs_closed_in_production_open_in_development(make_client):
    production = make_client()
    for path in ("/docs", "/redoc", "/openapi.json"):
        assert production.get(path).status_code == 404, path
    assert make_client(app_env="development").get("/openapi.json").status_code == 200


def test_page_is_capped(public_client):
    assert public_client.get("/api/v1/products?page=500").status_code == 200
    assert public_client.get("/api/v1/products?page=501").status_code == 422
