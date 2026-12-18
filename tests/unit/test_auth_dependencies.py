
from unittest.mock import AsyncMock, MagicMock

import pytest
from fastapi import HTTPException

import src.api.dependencies as auth_dependencies
from src.api.dependencies import get_current_user, require_roles
from src.models.user import User, UserRole


def create_test_user(
    role: UserRole = UserRole.ADMIN,
    is_active: bool = True,
) -> User:
    return User(
        id=1,
        full_name="Test User",
        email="test@example.com",
        hashed_password="test-hash",
        role=role,
        is_active=is_active,
    )


def create_mock_session(user):
    session = AsyncMock()

    result = MagicMock()
    result.scalar_one_or_none.return_value = user

    session.execute.return_value = result

    return session


@pytest.mark.asyncio
async def test_get_current_user_returns_valid_user(monkeypatch):
    user = create_test_user()
    session = create_mock_session(user)

    monkeypatch.setattr(
        auth_dependencies,
        "decode_access_token",
        lambda token: {"sub": "1"},
    )

    result = await get_current_user(
        token="valid-token",
        session=session,
    )

    assert result is user
    session.execute.assert_awaited_once()


@pytest.mark.asyncio
async def test_get_current_user_rejects_invalid_token(monkeypatch):
    session = create_mock_session(None)

    monkeypatch.setattr(
        auth_dependencies,
        "decode_access_token",
        lambda token: None,
    )

    with pytest.raises(HTTPException) as exc_info:
        await get_current_user(
            token="invalid-token",
            session=session,
        )

    assert exc_info.value.status_code == 401
    session.execute.assert_not_awaited()


@pytest.mark.asyncio
async def test_get_current_user_rejects_invalid_subject(monkeypatch):
    session = create_mock_session(None)

    monkeypatch.setattr(
        auth_dependencies,
        "decode_access_token",
        lambda token: {"sub": "invalid-id"},
    )

    with pytest.raises(HTTPException) as exc_info:
        await get_current_user(
            token="valid-token",
            session=session,
        )

    assert exc_info.value.status_code == 401
    session.execute.assert_not_awaited()


@pytest.mark.asyncio
async def test_get_current_user_rejects_missing_user(monkeypatch):
    session = create_mock_session(None)

    monkeypatch.setattr(
        auth_dependencies,
        "decode_access_token",
        lambda token: {"sub": "99"},
    )

    with pytest.raises(HTTPException) as exc_info:
        await get_current_user(
            token="valid-token",
            session=session,
        )

    assert exc_info.value.status_code == 401


@pytest.mark.asyncio
async def test_get_current_user_rejects_inactive_user(monkeypatch):
    user = create_test_user(is_active=False)
    session = create_mock_session(user)

    monkeypatch.setattr(
        auth_dependencies,
        "decode_access_token",
        lambda token: {"sub": "1"},
    )

    with pytest.raises(HTTPException) as exc_info:
        await get_current_user(
            token="valid-token",
            session=session,
        )

    assert exc_info.value.status_code == 403


@pytest.mark.asyncio
async def test_require_roles_allows_authorized_user():
    user = create_test_user(role=UserRole.ADMIN)

    role_checker = require_roles(UserRole.ADMIN)

    result = await role_checker(current_user=user)

    assert result is user


@pytest.mark.asyncio
async def test_require_roles_rejects_unauthorized_user():
    user = create_test_user(role=UserRole.DRIVER)

    role_checker = require_roles(
        UserRole.ADMIN,
        UserRole.DISPATCHER,
    )

    with pytest.raises(HTTPException) as exc_info:
        await role_checker(current_user=user)

    assert exc_info.value.status_code == 403
