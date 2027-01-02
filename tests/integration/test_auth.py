
from unittest.mock import AsyncMock, MagicMock

import pytest
from fastapi.testclient import TestClient

from src.api.dependencies import get_current_user
from src.core.database import get_db_session
from src.main import create_application
from src.models.user import User, UserRole


def create_test_user(is_active=True):
    return User(
        id=1,
        full_name="Test User",
        email="test@example.com",
        hashed_password="test-hash",
        role=UserRole.ADMIN,
        is_active=is_active,
    )


def create_mock_session(user):
    session = AsyncMock()

    result = MagicMock()
    result.scalar_one_or_none.return_value = user

    session.execute.return_value = result

    return session


@pytest.fixture
def app():
    application = create_application()
    yield application
    application.dependency_overrides.clear()


def test_login_returns_access_token(app, monkeypatch):
    from src.api.v1 import auth

    user = create_test_user()
    session = create_mock_session(user)

    async def override_db():
        yield session

    app.dependency_overrides[get_db_session] = override_db

    monkeypatch.setattr(
        auth,
        "verify_password",
        lambda plain, hashed: True,
    )
    monkeypatch.setattr(
        auth,
        "create_access_token",
        lambda subject: "test-access-token",
    )

    with TestClient(app) as client:
        response = client.post(
            "/api/v1/auth/login",
            data={
                "username": "test@example.com",
                "password": "CorrectPassword123!",
            },
        )

    assert response.status_code == 200
    assert response.json() == {
        "access_token": "test-access-token",
        "token_type": "bearer",
    }


def test_login_rejects_wrong_password(app, monkeypatch):
    from src.api.v1 import auth

    user = create_test_user()
    session = create_mock_session(user)

    async def override_db():
        yield session

    app.dependency_overrides[get_db_session] = override_db

    monkeypatch.setattr(
        auth,
        "verify_password",
        lambda plain, hashed: False,
    )

    with TestClient(app) as client:
        response = client.post(
            "/api/v1/auth/login",
            data={
                "username": "test@example.com",
                "password": "WrongPassword123!",
            },
        )

    assert response.status_code == 401
    assert response.json()["detail"] == "Incorrect email or password"


def test_login_rejects_unknown_email(app, monkeypatch):
    from src.api.v1 import auth

    session = create_mock_session(None)

    async def override_db():
        yield session

    app.dependency_overrides[get_db_session] = override_db

    monkeypatch.setattr(
        auth,
        "verify_password",
        lambda plain, hashed: True,
    )

    with TestClient(app) as client:
        response = client.post(
            "/api/v1/auth/login",
            data={
                "username": "unknown@example.com",
                "password": "AnyPassword123!",
            },
        )

    assert response.status_code == 401


def test_login_rejects_inactive_user(app, monkeypatch):
    from src.api.v1 import auth

    user = create_test_user(is_active=False)
    session = create_mock_session(user)

    async def override_db():
        yield session

    app.dependency_overrides[get_db_session] = override_db

    monkeypatch.setattr(
        auth,
        "verify_password",
        lambda plain, hashed: True,
    )

    with TestClient(app) as client:
        response = client.post(
            "/api/v1/auth/login",
            data={
                "username": "test@example.com",
                "password": "CorrectPassword123!",
            },
        )

    assert response.status_code == 403
    assert response.json()["detail"] == "Inactive user account"


def test_current_user_endpoint_returns_safe_profile(app):
    user = create_test_user()

    app.dependency_overrides[get_current_user] = lambda: user

    with TestClient(app) as client:
        response = client.get("/api/v1/auth/me")

    assert response.status_code == 200

    data = response.json()

    assert data["id"] == 1
    assert data["email"] == "test@example.com"
    assert data["role"] == "admin"
    assert data["is_active"] is True
    assert "hashed_password" not in data
    assert "password" not in data

def test_login_rate_limit_returns_429(app, monkeypatch):
    from src.api.v1 import auth
    from src.core.rate_limiter import limiter

    limiter.reset()

    user = create_test_user()
    session = create_mock_session(user)

    async def override_db():
        yield session

    app.dependency_overrides[get_db_session] = override_db

    monkeypatch.setattr(
        auth,
        "verify_password",
        lambda plain, hashed: True,
    )
    monkeypatch.setattr(
        auth,
        "create_access_token",
        lambda subject: "test-access-token",
    )

    try:
        with TestClient(app) as client:
            responses = [
                client.post(
                    "/api/v1/auth/login",
                    data={
                        "username": "test@example.com",
                        "password": "CorrectPassword123!",
                    },
                )
                for _ in range(6)
            ]

        assert all(response.status_code == 200 for response in responses[:5])
        assert responses[5].status_code == 429

    finally:
        limiter.reset()
