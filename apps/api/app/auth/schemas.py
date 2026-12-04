from pydantic import BaseModel, Field


class SessionResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_at: int


class RegisterRequest(BaseModel):
    email: str = Field(min_length=5, max_length=255)
    password: str = Field(min_length=8, max_length=128)


class LoginRequest(BaseModel):
    email: str = Field(min_length=5, max_length=255)
    password: str = Field(min_length=1, max_length=128)


class RefreshRequest(BaseModel):
    refresh_token: str = Field(min_length=10, max_length=4096)


class TokenPairResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_at: int
    refresh_expires_at: int


class UserProfileResponse(BaseModel):
    id: str
    email: str
