from typing import Annotated

from fastapi import APIRouter, Depends, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.dependencies import (
    decode_jwt,
    get_current_user_id,
    hash_password,
    issue_token_pair,
    verify_password,
)
from app.auth.schemas import (
    LoginRequest,
    RefreshRequest,
    RegisterRequest,
    TokenPairResponse,
    UserProfileResponse,
)
from app.core.exceptions import AuthenticationError, InvalidRequestError
from app.core.rate_limit import enforce_rate_limit
from app.db.session import get_db
from app.models.byod import User

router = APIRouter(prefix="/auth", tags=["auth"])
Db = Annotated[Session, Depends(get_db)]
UserId = Annotated[str, Depends(get_current_user_id)]


@router.post("/register", response_model=TokenPairResponse, status_code=status.HTTP_201_CREATED,
             dependencies=[Depends(enforce_rate_limit)])
def register(request: RegisterRequest, db: Db):
    email = request.email.strip().lower()
    if "@" not in email or "." not in email.split("@")[-1]:
        raise InvalidRequestError("A valid email address is required")
    existing = db.scalar(select(User).where(User.email == email))
    if existing:
        raise InvalidRequestError("An account with this email already exists")
    user = User(email=email, password_hash=hash_password(request.password))
    db.add(user)
    db.commit()
    db.refresh(user)
    return issue_token_pair(user.id, user.email)


@router.post("/login", response_model=TokenPairResponse, dependencies=[Depends(enforce_rate_limit)])
def login(request: LoginRequest, db: Db):
    email = request.email.strip().lower()
    user = db.scalar(select(User).where(User.email == email))
    if not user or not verify_password(request.password, user.password_hash):
        raise AuthenticationError("Invalid email or password")
    return issue_token_pair(user.id, user.email)


@router.post("/refresh", response_model=TokenPairResponse, dependencies=[Depends(enforce_rate_limit)])
def refresh(request: RefreshRequest, db: Db):
    payload = decode_jwt(request.refresh_token, expected_type="refresh")
    user = db.scalar(select(User).where(User.id == payload["sub"]))
    if not user:
        raise AuthenticationError("User account no longer exists")
    return issue_token_pair(user.id, user.email)


@router.get("/me", response_model=UserProfileResponse)
def me(user_id: UserId, db: Db):
    user = db.scalar(select(User).where(User.id == user_id))
    if not user:
        raise AuthenticationError("User account not found")
    return {"id": user.id, "email": user.email}
