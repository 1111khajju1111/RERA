"""Pydantic schemas for authentication and user profiles."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Optional

from pydantic import BaseModel, EmailStr, Field


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    full_name: str = Field(min_length=2, max_length=200)
    organization: Optional[str] = Field(default=None, max_length=200)
    professional_role: Optional[str] = Field(default="Architect / Engineer", max_length=120)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class ForgotPasswordRequest(BaseModel):
    email: EmailStr


class ResetPasswordRequest(BaseModel):
    token: str = Field(min_length=10)
    new_password: str = Field(min_length=8, max_length=128)


class ProfileUpdateRequest(BaseModel):
    full_name: Optional[str] = Field(default=None, min_length=2, max_length=200)
    organization: Optional[str] = Field(default=None, max_length=200)
    professional_role: Optional[str] = Field(default=None, max_length=120)
    profile_image_url: Optional[str] = Field(default=None, max_length=2000)


class UserProfileResponse(BaseModel):
    id: uuid.UUID
    email: EmailStr
    is_active: bool
    is_admin: bool
    full_name: str
    organization: Optional[str] = None
    professional_role: Optional[str] = None
    profile_image_url: Optional[str] = None
    created_at: datetime
    last_login_at: Optional[datetime] = None


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in_minutes: int
    user: UserProfileResponse
