import base64
import binascii
import hashlib
import hmac
import json
import secrets
import time
import uuid
from typing import Annotated

from fastapi import Depends, Header
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.core.config import settings
from app.core.exceptions import AuthenticationError, DependencyError

bearer_scheme = HTTPBearer(auto_error=False)


def _b64u_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).decode().rstrip("=")


def _b64u_decode(data: str) -> bytes:
    return base64.urlsafe_b64decode(data + "=" * (-len(data) % 4))


def _session_key() -> bytes:
    secret = settings.CONNECTION_ENCRYPTION_KEY
    if not secret:
        raise DependencyError("CONNECTION_ENCRYPTION_KEY is required for saved connection sessions")
    try:
        key_material = base64.b64decode(secret.encode(), altchars=b"-_", validate=True)
    except (binascii.Error, ValueError) as exc:
        raise DependencyError("CONNECTION_ENCRYPTION_KEY is invalid") from exc
    if len(key_material) != 32:
        raise DependencyError("CONNECTION_ENCRYPTION_KEY is invalid")
    return hmac.new(key_material, b"querymindai/workspace-session/v1", hashlib.sha256).digest()


def _jwt_key() -> bytes:
    if settings.JWT_SECRET_KEY:
        return hmac.new(settings.JWT_SECRET_KEY.encode(), b"querymindai/jwt/v1", hashlib.sha256).digest()
    return _session_key()


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 100_000)
    return f"pbkdf2_sha256$100000${_b64u_encode(salt)}${_b64u_encode(digest)}"


def verify_password(password: str, stored: str) -> bool:
    try:
        algo, iters, salt_b64, digest_b64 = stored.split("$", 3)
        if algo != "pbkdf2_sha256":
            return False
        candidate = hashlib.pbkdf2_hmac("sha256", password.encode(), _b64u_decode(salt_b64), int(iters))
        return hmac.compare_digest(candidate, _b64u_decode(digest_b64))
    except (ValueError, binascii.Error):
        return False


def create_jwt(user_id: str, token_type: str, ttl_seconds: int) -> tuple[str, int]:
    now = int(time.time())
    exp = now + ttl_seconds
    header = _b64u_encode(json.dumps({"alg": "HS256", "typ": "JWT"}, separators=(",", ":")).encode())
    payload = _b64u_encode(json.dumps({
        "sub": user_id,
        "type": token_type,
        "iat": now,
        "exp": exp,
        "jti": uuid.uuid4().hex,
    }, separators=(",", ":")).encode())
    signing_input = f"{header}.{payload}".encode()
    signature = _b64u_encode(hmac.new(_jwt_key(), signing_input, hashlib.sha256).digest())
    return f"{header}.{payload}.{signature}", exp


def decode_jwt(token: str, expected_type: str) -> dict:
    try:
        header_b64, payload_b64, sig_b64 = token.split(".", 2)
        if not header_b64.isascii() or not payload_b64.isascii() or not sig_b64.isascii():
            raise ValueError
        expected_sig = _b64u_encode(hmac.new(_jwt_key(), f"{header_b64}.{payload_b64}".encode(), hashlib.sha256).digest())
        if not hmac.compare_digest(sig_b64, expected_sig):
            raise ValueError
        payload = json.loads(_b64u_decode(payload_b64))
        if payload.get("type") != expected_type or int(payload["exp"]) <= int(time.time()):
            raise ValueError
        if not str(payload.get("sub", "")).startswith("usr_"):
            raise ValueError
        return payload
    except (ValueError, TypeError, KeyError, json.JSONDecodeError, binascii.Error) as exc:
        raise AuthenticationError("The token is invalid or expired") from exc


def issue_token_pair(user_id: str) -> dict:
    access_token, expires_at = create_jwt(user_id, "access", settings.ACCESS_TOKEN_TTL_SECONDS)
    refresh_token, refresh_expires_at = create_jwt(user_id, "refresh", settings.REFRESH_TOKEN_TTL_SECONDS)
    return {
        "access_token": access_token,
        "refresh_token": refresh_token,
        "token_type": "bearer",
        "expires_at": expires_at,
        "refresh_expires_at": refresh_expires_at,
    }


def issue_session() -> tuple[str, str, int]:
    user_id = f"usr_{uuid.uuid4().hex}"
    expires_at = int(time.time()) + settings.AUTH_SESSION_TTL_SECONDS
    body = _b64u_encode(json.dumps({"sub": user_id, "exp": expires_at}, separators=(",", ":")).encode())
    signature = _b64u_encode(hmac.new(_session_key(), body.encode(), hashlib.sha256).digest())
    return f"{body}.{signature}", user_id, expires_at


def get_current_user_id(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)] = None,
    authorization: Annotated[str | None, Header(max_length=4096, include_in_schema=False)] = None,
) -> str:
    raw_token: str | None = None
    if isinstance(credentials, str):
        if credentials.startswith("Bearer "):
            raw_token = credentials[7:]
    elif credentials is not None:
        raw_token = credentials.credentials
    elif authorization and authorization.startswith("Bearer "):
        raw_token = authorization[7:]

    if not raw_token:
        raise AuthenticationError("A valid Bearer token is required")

    if raw_token.count(".") == 2:
        return str(decode_jwt(raw_token, expected_type="access")["sub"])

    try:
        body, supplied = raw_token.split(".", 1)
        if not body.isascii() or not supplied.isascii():
            raise ValueError
        expected = _b64u_encode(hmac.new(_session_key(), body.encode(), hashlib.sha256).digest())
        if not hmac.compare_digest(supplied, expected):
            raise ValueError
        payload = json.loads(_b64u_decode(body))
        if int(payload["exp"]) <= int(time.time()) or not str(payload["sub"]).startswith("usr_"):
            raise ValueError
        return str(payload["sub"])
    except (ValueError, TypeError, KeyError, json.JSONDecodeError, binascii.Error) as exc:
        raise AuthenticationError("The workspace session is invalid or expired") from exc
