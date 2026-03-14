from datetime import datetime

from pydantic import Field, field_validator

from app.schemas.common import StrictModel


class RegisterRequest(StrictModel):
    email: str
    password: str = Field(min_length=8, max_length=128)
    display_name: str | None = Field(default=None, max_length=120)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        normalized = value.strip().lower()
        if "@" not in normalized or normalized.startswith("@") or normalized.endswith("@"):
            raise ValueError("Enter a valid email address.")
        return normalized


class LoginRequest(StrictModel):
    email: str
    password: str = Field(min_length=8, max_length=128)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        normalized = value.strip().lower()
        if "@" not in normalized or normalized.startswith("@") or normalized.endswith("@"):
            raise ValueError("Enter a valid email address.")
        return normalized


class AuthUser(StrictModel):
    id: str
    email: str
    display_name: str | None = None
    created_at: datetime


class SessionResponse(StrictModel):
    user: AuthUser | None = None
    expires_at: datetime | None = None
