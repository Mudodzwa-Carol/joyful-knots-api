import pytest
from fastapi import HTTPException

from app.rate_limit import RateLimiter
from tests.conftest import ADMIN_EMAIL


def test_limiter_blocks_after_limit_then_recovers():
    limiter = RateLimiter(limit=3, window_seconds=60)
    for second in (0, 1, 2):
        limiter.check("1.2.3.4", now=second)
    with pytest.raises(HTTPException) as refused:
        limiter.check("1.2.3.4", now=3)
    assert refused.value.status_code == 429
    limiter.check("1.2.3.4", now=61)     # the first request has left the window


def test_limiter_counts_each_client_separately():
    limiter = RateLimiter(limit=1, window_seconds=60)
    limiter.check("1.1.1.1", now=0)
    limiter.check("2.2.2.2", now=0)      # a different client isn't affected


def test_sixth_login_attempt_is_429(client):
    for _ in range(5):
        r = client.post("/auth/login", json={"email": ADMIN_EMAIL, "password": "wrong"})
        assert r.status_code == 401
    r = client.post("/auth/login", json={"email": ADMIN_EMAIL, "password": "wrong"})
    assert r.status_code == 429
    assert int(r.headers["Retry-After"]) > 0


def test_order_lookups_are_limited(client):
    for _ in range(30):
        assert client.get("/orders/JK-GUESS").status_code == 404
    assert client.get("/orders/JK-GUESS").status_code == 429
