
from datetime import timedelta

from src.core.security import (
    create_access_token,
    decode_access_token,
    get_password_hash,
    verify_password,
)


def test_password_is_hashed():
    password = "TestPassword123!"

    hashed_password = get_password_hash(password)

    assert hashed_password != password
    assert hashed_password.startswith("$argon2")


def test_password_verification_succeeds():
    password = "TestPassword123!"
    hashed_password = get_password_hash(password)

    assert verify_password(password, hashed_password) is True


def test_wrong_password_is_rejected():
    hashed_password = get_password_hash("TestPassword123!")

    assert verify_password(
        "WrongPassword123!",
        hashed_password,
    ) is False


def test_access_token_contains_subject():
    token = create_access_token("user-123")

    payload = decode_access_token(token)

    assert payload is not None
    assert payload["sub"] == "user-123"
    assert "exp" in payload
    assert "iat" in payload


def test_expired_access_token_is_rejected():
    token = create_access_token(
        "user-123",
        expires_delta=timedelta(seconds=-1),
    )

    assert decode_access_token(token) is None


def test_invalid_access_token_is_rejected():
    assert decode_access_token("invalid.token.value") is None


def test_empty_subject_is_rejected():
    token = create_access_token("")

    assert decode_access_token(token) is None
