import pytest
from cryptography.fernet import Fernet

from app.auth.dependencies import (
    decode_jwt,
    get_current_user_id,
    hash_password,
    issue_session,
    issue_token_pair,
    verify_password,
)
from app.core.config import settings
from app.core.exceptions import AuthenticationError, DependencyError


def test_signed_session_subject_cannot_be_forged(monkeypatch):
    monkeypatch.setattr(settings, "CONNECTION_ENCRYPTION_KEY", Fernet.generate_key().decode())
    token,user_id,_=issue_session()
    assert get_current_user_id(f"Bearer {token}")==user_id
    with pytest.raises(AuthenticationError): get_current_user_id(f"Bearer {token}tampered")


def test_session_requires_connection_encryption_key(monkeypatch):
    monkeypatch.setattr(settings, "CONNECTION_ENCRYPTION_KEY", None)
    monkeypatch.setattr(settings, "JWT_SECRET_KEY", None)
    with pytest.raises(DependencyError, match="CONNECTION_ENCRYPTION_KEY"):
        issue_session()


def test_jwt_access_and_refresh_tokens(monkeypatch):
    monkeypatch.setattr(settings, "JWT_SECRET_KEY", "super-secret-jwt-key-for-tests")
    pair = issue_token_pair("usr_123")
    assert get_current_user_id(f"Bearer {pair['access_token']}") == "usr_123"
    # Refresh token must not be accepted as an access token.
    with pytest.raises(AuthenticationError):
        get_current_user_id(f"Bearer {pair['refresh_token']}")
    refresh_payload = decode_jwt(pair["refresh_token"], expected_type="refresh")
    assert refresh_payload["sub"] == "usr_123"


def test_non_ascii_token_signature_raises_auth_error(monkeypatch):
    monkeypatch.setattr(settings, "JWT_SECRET_KEY", "super-secret-jwt-key-for-tests")
    pair = issue_token_pair("usr_123")
    header, payload, _ = pair["access_token"].split(".")
    with pytest.raises(AuthenticationError):
        get_current_user_id(f"Bearer {header}.{payload}.é")
    with pytest.raises(AuthenticationError):
        get_current_user_id("Bearer abc.é")


def test_password_hashing_and_verification():
    hashed = hash_password("StrongPass123!")
    assert verify_password("StrongPass123!", hashed) is True
    assert verify_password("WrongPass", hashed) is False


def test_query_history_requires_auth(client):
    res = client.get("/api/v1/query-history")
    assert res.status_code == 401


def test_enabling_jwt_secret_preserves_workspace_session_verification(monkeypatch):
    monkeypatch.setattr(settings, "CONNECTION_ENCRYPTION_KEY", Fernet.generate_key().decode())
    monkeypatch.setattr(settings, "JWT_SECRET_KEY", None)
    token, user_id, _ = issue_session()
    monkeypatch.setattr(settings, "JWT_SECRET_KEY", "enabled-later-jwt-secret")
    assert get_current_user_id(f"Bearer {token}") == user_id
