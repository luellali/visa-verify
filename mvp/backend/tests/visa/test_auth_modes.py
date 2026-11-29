from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.deps import get_db
from app.api.routes import login, users
from app.core.config import settings


def test_cloud_mode_rejects_local_registration_and_login(monkeypatch):
    monkeypatch.setattr(settings, "AUTH_PROVIDER", "supabase")
    app = FastAPI()
    app.include_router(users.router)
    app.include_router(login.router)
    app.dependency_overrides[get_db] = lambda: None
    client = TestClient(app)
    signup = client.post(
        "/users/signup",
        json={"email": "test@example.com", "password": "a-strong-password"},
    )
    assert signup.status_code == 404
    login_result = client.post(
        "/login/access-token",
        data={"username": "test@example.com", "password": "a-strong-password"},
    )
    assert login_result.status_code == 404
