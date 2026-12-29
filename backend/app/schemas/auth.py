"""Pydantic schemas for authentication, user profiles, and admin role management."""

from datetime import datetime
from typing import Literal
import uuid

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

AllowedLang = Literal["en", "fr", "ar", "es", "it"]
AllowedRole = Literal["visitor", "provider", "admin"]


def _validate_password_strength(value: str) -> str:
    if len(value) < 10:
        raise ValueError("Password must be at least 10 characters long.")
    if not any(ch.isalpha() for ch in value) or not any(ch.isdigit() for ch in value):
        raise ValueError("Password must include at least one letter and one digit.")
    return value


class RegisterRequest(BaseModel):
    """Payload to register a new email/password account (always defaults to provider)."""

    email: EmailStr
    password: str = Field(min_length=10, max_length=128)
    full_name: str | None = Field(default=None, max_length=150)
    preferred_lang: AllowedLang = "en"

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: EmailStr) -> str:
        return str(value).strip().lower()

    @field_validator("password")
    @classmethod
    def check_password(cls, value: str) -> str:
        return _validate_password_strength(value)


class LoginRequest(BaseModel):
    """Payload to authenticate with email and password."""

    email: EmailStr
    password: str = Field(min_length=1, max_length=128)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: EmailStr) -> str:
        return str(value).strip().lower()


class RefreshRequest(BaseModel):
    """Payload to rotate a refresh token and obtain a new access token."""

    refresh_token: str | None = Field(default=None, min_length=10, max_length=2048)


class ProfileUpdateRequest(BaseModel):
    """Payload to update authenticated user profile fields."""

    full_name: str | None = Field(default=None, max_length=150)
    preferred_lang: AllowedLang | None = None


class ChangePasswordRequest(BaseModel):
    """Payload to change a local account password."""

    current_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=10, max_length=128)

    @field_validator("new_password")
    @classmethod
    def check_new_password(cls, value: str) -> str:
        return _validate_password_strength(value)


class DeleteAccountRequest(BaseModel):
    """Optional password confirmation when deleting a local account."""

    password: str | None = Field(default=None, max_length=128)


class EmailTokenRequest(BaseModel):
    """Token payload for email verification confirmation."""

    token: str = Field(min_length=10, max_length=2048)


class PasswordResetRequest(BaseModel):
    """Payload to request a single-use password reset link."""

    email: EmailStr

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: EmailStr) -> str:
        return str(value).strip().lower()


class PasswordResetConfirmRequest(BaseModel):
    """Payload to complete password reset with token and new password."""

    token: str = Field(min_length=10, max_length=2048)
    new_password: str = Field(min_length=10, max_length=128)

    @field_validator("new_password")
    @classmethod
    def check_new_password(cls, value: str) -> str:
        return _validate_password_strength(value)


class RoleUpdateRequest(BaseModel):
    """Admin-only payload to change a user's role."""

    role: AllowedRole


class UserStatusUpdateRequest(BaseModel):
    """Admin-only payload to activate or suspend a user account."""

    is_active: bool


class UserPublic(BaseModel):
    """Public-safe representation of a user (never exposes password_hash)."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: str
    full_name: str | None
    role: AllowedRole
    oauth_provider: str
    preferred_lang: AllowedLang
    email_verified: bool = False
    is_active: bool
    created_at: datetime
    _links: dict[str, str] = {}


class TokenResponse(BaseModel):
    """RFC 6749-aligned token response paired with user summary and HATEOAS links."""

    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int
    user: UserPublic
    links: dict[str, str] = Field(alias="_links", default_factory=dict)

    model_config = ConfigDict(populate_by_name=True)
