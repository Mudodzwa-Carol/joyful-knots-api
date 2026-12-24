import os

from dotenv import load_dotenv

# Point the app at the TEST database before anything else is imported.
load_dotenv()
test_url = os.environ.get("TEST_DATABASE_URL", "")
if "test" not in test_url:
    raise RuntimeError("Set TEST_DATABASE_URL to a database with 'test' in its name. "
                       "Tests wipe the database they use.")
os.environ["DATABASE_URL"] = test_url
os.environ.setdefault("SECRET_KEY", "test-only-secret-at-least-32-characters-long")

import psycopg  # noqa: E402
import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.auth import password_hash  # noqa: E402
from app.main import app  # noqa: E402
from app.rate_limit import login_limiter, lookup_limiter  # noqa: E402

ADMIN_EMAIL = "admin@example.com"
ADMIN_PASSWORD = "correct-horse-battery"


@pytest.fixture(autouse=True)
def fresh_db():
    """Rebuild tables and sample data before every single test."""
    with psycopg.connect(test_url) as conn:
        conn.execute(open("schema.sql").read())
        conn.execute(open("seed.sql").read())
        conn.execute(
            "INSERT INTO admins (email, password_hash) VALUES (%s, %s)",
            (ADMIN_EMAIL, password_hash.hash(ADMIN_PASSWORD)),
        )


@pytest.fixture(autouse=True)
def fresh_limits():
    """Every test starts with nobody rate-limited."""
    login_limiter.reset()
    lookup_limiter.reset()


@pytest.fixture
def client():
    return TestClient(app)


@pytest.fixture
def admin_headers(client):
    r = client.post("/auth/login", json={"email": ADMIN_EMAIL, "password": ADMIN_PASSWORD})
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


@pytest.fixture
def place_order(client):
    """Helper: place an order and return the response."""
    def _place(items, key="key-00000001"):
        body = {"customer_name": "Thandi", "customer_email": "thandi@example.com",
                "items": items}
        return client.post("/orders", json=body, headers={"Idempotency-Key": key})
    return _place
