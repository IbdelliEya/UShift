import os

os.environ.setdefault(
    "DATABASE_URL", "postgresql+psycopg://shiftsync:shiftsync@localhost:5432/shiftsync_test"
)
os.environ.setdefault("SECRET_KEY", "test-secret-key-that-is-long-enough-1234567890")
os.environ.setdefault("CORS_ORIGINS", "http://localhost:5173")

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.database import Base, engine  # noqa: E402
from app.main import app  # noqa: E402
from app.rate_limit import auth_limiter  # noqa: E402
from app.routers.chat import message_limiter  # noqa: E402


@pytest.fixture(autouse=True)
def clean_db():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    auth_limiter.reset()
    message_limiter.reset()
    yield


@pytest.fixture
def client():
    with TestClient(app) as c:
        yield c


def auth_header(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def make_manager(client):
    def _make(email="boss@cafe.tn", business="Cafe Jasmin", password="Secret123"):
        r = client.post(
            "/api/auth/register",
            json={"business_name": business, "name": "Manager", "email": email, "password": password},
        )
        assert r.status_code == 201, r.text
        return r.json()["access_token"]

    return _make


@pytest.fixture
def make_employee(client):
    def _make(manager_token, email, name="Employee", max_hours=40, password="Worker123"):
        r = client.post(
            "/api/team",
            headers=auth_header(manager_token),
            json={"name": name, "email": email, "password": password, "max_hours_per_week": max_hours},
        )
        assert r.status_code == 201, r.text
        login = client.post("/api/auth/login", json={"email": email, "password": password})
        assert login.status_code == 200, login.text
        return r.json()["id"], login.json()["access_token"]

    return _make
