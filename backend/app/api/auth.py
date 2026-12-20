"""Authentication, session, password reset, and profile management endpoints."""

from __future__ import annotations

import hashlib
import io
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile, status
from fastapi.responses import FileResponse
from PIL import Image
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_db
from app.core.deps import get_current_user
from app.core.security import (
    create_access_token,
    generate_reset_token,
    hash_password,
    verify_password,
)
from app.models.auth import PasswordResetToken, Profile, User
from app.models.mixins import utcnow
from app.schemas.auth import (
    ForgotPasswordRequest,
    LoginRequest,
    ProfileUpdateRequest,
    RegisterRequest,
    ResetPasswordRequest,
    TokenResponse,
    UserProfileResponse,
)
from app.services.activity_service import log_activity

router = APIRouter(prefix="/api/auth", tags=["Authentication"])
users_router = APIRouter(prefix="/api/users", tags=["Users"])


def _serialize_user(user: User, profile: Optional[Profile]) -> UserProfileResponse:
    return UserProfileResponse(
        id=user.id,
        email=user.email,
        is_active=user.is_active,
        is_admin=user.is_admin,
        full_name=profile.full_name if profile else user.email.split("@")[0],
        organization=profile.organization if profile else None,
        professional_role=profile.professional_role if profile else None,
        profile_image_url=profile.profile_image_url if profile else None,
        created_at=user.created_at,
        last_login_at=user.last_login_at,
    )


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest, db: Session = Depends(get_db)) -> TokenResponse:
    """Register a new engineer/architect account with hashed password and profile."""
    existing = db.scalar(select(User).where(User.email == payload.email.lower().strip()))
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )

    now = utcnow()
    user = User(
        email=payload.email.lower().strip(),
        password_hash=hash_password(payload.password),
        is_active=True,
        is_admin=payload.email.lower().strip() in get_settings().admin_email_list,
        last_login_at=now,
    )
    db.add(user)
    db.flush()

    profile = Profile(
        user_id=user.id,
        full_name=payload.full_name.strip(),
        organization=payload.organization.strip() if payload.organization else None,
        professional_role=payload.professional_role.strip() if payload.professional_role else None,
    )
    db.add(profile)
    log_activity(
        db,
        user_id=user.id,
        action_type="ACCOUNT_CREATED",
        description=f"Registered account for {user.email}",
        entity_type="user",
        entity_id=str(user.id),
    )
    db.commit()
    db.refresh(user)
    db.refresh(profile)

    settings = get_settings()
    token = create_access_token(subject=str(user.id), extra_claims={"email": user.email})
    return TokenResponse(
        access_token=token,
        expires_in_minutes=settings.access_token_expire_minutes,
        user=_serialize_user(user, profile),
    )


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)) -> TokenResponse:
    """Authenticate credentials and issue short-lived JWT access token."""
    user = db.scalar(select(User).where(User.email == payload.email.lower().strip()))
    if user is None or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is deactivated.",
        )

    user.last_login_at = utcnow()
    log_activity(
        db,
        user_id=user.id,
        action_type="USER_LOGIN",
        description=f"User {user.email} signed in",
        entity_type="user",
        entity_id=str(user.id),
    )
    db.commit()
    db.refresh(user)

    settings = get_settings()
    token = create_access_token(subject=str(user.id), extra_claims={"email": user.email})
    return TokenResponse(
        access_token=token,
        expires_in_minutes=settings.access_token_expire_minutes,
        user=_serialize_user(user, user.profile),
    )


@router.post("/logout")
def logout(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict:
    """Record logout event; client discards short-lived bearer token."""
    log_activity(
        db,
        user_id=current_user.id,
        action_type="USER_LOGOUT",
        description=f"User {current_user.email} signed out",
        entity_type="user",
        entity_id=str(current_user.id),
    )
    db.commit()
    return {"message": "Signed out successfully."}


@router.post("/forgot-password")
def forgot_password(payload: ForgotPasswordRequest, db: Session = Depends(get_db)) -> dict:
    """Generate a single-use password reset token. Never leaks account existence."""
    user = db.scalar(select(User).where(User.email == payload.email.lower().strip()))
    settings = get_settings()
    dev_token: Optional[str] = None
    if user is not None:
        raw_token = generate_reset_token()
        token_hash = hashlib.sha256(raw_token.encode("utf-8")).hexdigest()
        reset_record = PasswordResetToken(
            user_id=user.id,
            token_hash=token_hash,
            expires_at=datetime.now(timezone.utc) + timedelta(minutes=30),
        )
        db.add(reset_record)
        log_activity(
            db,
            user_id=user.id,
            action_type="PASSWORD_RESET_REQUESTED",
            description="Password reset token issued",
            entity_type="user",
            entity_id=str(user.id),
        )
        db.commit()
        if not settings.is_production:
            dev_token = raw_token

    response = {
        "message": "If an account exists for that email, a password reset link/token has been generated.",
    }
    if dev_token:
        response["development_reset_token"] = dev_token
    return response


@router.post("/reset-password")
def reset_password(payload: ResetPasswordRequest, db: Session = Depends(get_db)) -> dict:
    """Verify reset token and update password securely."""
    token_hash = hashlib.sha256(payload.token.encode("utf-8")).hexdigest()
    record = db.scalar(select(PasswordResetToken).where(PasswordResetToken.token_hash == token_hash))
    if record is None or record.used_at is not None or record.expires_at < utcnow():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or expired password reset token.",
        )

    user = db.get(User, record.user_id)
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")

    user.password_hash = hash_password(payload.new_password)
    record.used_at = utcnow()
    log_activity(
        db,
        user_id=user.id,
        action_type="PASSWORD_RESET_COMPLETED",
        description="Password updated via reset token",
        entity_type="user",
        entity_id=str(user.id),
    )
    db.commit()
    return {"message": "Password reset successfully."}


@users_router.get("/me", response_model=UserProfileResponse)
def get_me(current_user: User = Depends(get_current_user)) -> UserProfileResponse:
    """Return authenticated user's profile and timestamps."""
    return _serialize_user(current_user, current_user.profile)


@users_router.patch("/me", response_model=UserProfileResponse)
def update_me(
    payload: ProfileUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> UserProfileResponse:
    """Update authenticated user's professional profile."""
    profile = current_user.profile
    if profile is None:
        profile = Profile(user_id=current_user.id, full_name=current_user.email.split("@")[0])
        db.add(profile)

    if payload.full_name is not None:
        profile.full_name = payload.full_name.strip()
    if payload.organization is not None:
        profile.organization = payload.organization.strip() or None
    if payload.professional_role is not None:
        profile.professional_role = payload.professional_role.strip() or None
    if payload.profile_image_url is not None:
        profile.profile_image_url = payload.profile_image_url.strip() or None

    log_activity(
        db,
        user_id=current_user.id,
        action_type="PROFILE_UPDATED",
        description="Updated user profile details",
        entity_type="profile",
        entity_id=str(current_user.id),
    )
    db.commit()
    db.refresh(current_user)
    db.refresh(profile)
    return _serialize_user(current_user, profile)


ALLOWED_AVATAR_TYPES = {
    "image/jpeg": ("jpg", "JPEG"),
    "image/jpg": ("jpg", "JPEG"),
    "image/png": ("png", "PNG"),
    "image/webp": ("webp", "WEBP"),
}
MAX_AVATAR_BYTES = 5 * 1024 * 1024


def _delete_existing_user_avatars(avatars_dir: Path, user_id: uuid.UUID) -> None:
    if not avatars_dir.exists():
        return
    prefix = f"{user_id}_"
    for p in avatars_dir.iterdir():
        if p.is_file() and p.name.startswith(prefix):
            p.unlink(missing_ok=True)


@users_router.post("/me/avatar", response_model=UserProfileResponse)
async def upload_avatar(
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> UserProfileResponse:
    """Securely upload a JPEG, PNG, or WebP profile picture via multipart/form-data."""
    content_type = (file.content_type or "").lower()
    if content_type not in ALLOWED_AVATAR_TYPES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid profile image type. Only JPEG, PNG, and WebP images are accepted.",
        )

    ext_default, expected_pil_format = ALLOWED_AVATAR_TYPES[content_type]
    raw = await file.read()
    if not raw:
        raise HTTPException(status_code=400, detail="Uploaded image file is empty.")
    if len(raw) > MAX_AVATAR_BYTES:
        raise HTTPException(status_code=413, detail="Profile image exceeds 5 MB limit.")

    # Verify actual image signature & reject SVG/executables/corrupted payloads
    try:
        with Image.open(io.BytesIO(raw)) as img:
            img.verify()
        with Image.open(io.BytesIO(raw)) as img_fmt:
            if img_fmt.format not in {"JPEG", "PNG", "WEBP"}:
                raise ValueError(f"Unsupported image format: {img_fmt.format}")
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="File is not a valid JPEG, PNG, or WebP image.",
        ) from exc

    settings = get_settings()
    avatars_dir = Path(settings.upload_dir) / "avatars"
    avatars_dir.mkdir(parents=True, exist_ok=True)
    _delete_existing_user_avatars(avatars_dir, current_user.id)

    ext = "jpg" if expected_pil_format == "JPEG" else ext_default
    dest = avatars_dir / f"{current_user.id}_{uuid.uuid4().hex[:10]}.{ext}"
    dest.write_bytes(raw)

    profile = current_user.profile
    if profile is None:
        profile = Profile(user_id=current_user.id, full_name=current_user.email.split("@")[0])
        db.add(profile)

    profile.profile_image_url = f"/api/users/me/avatar?v={uuid.uuid4().hex[:8]}"
    log_activity(
        db,
        user_id=current_user.id,
        action_type="AVATAR_UPDATED",
        description="Uploaded new profile picture",
        entity_type="profile",
        entity_id=str(current_user.id),
    )
    db.commit()
    db.refresh(current_user)
    db.refresh(profile)
    return _serialize_user(current_user, profile)


@users_router.get("/me/avatar")
def get_my_avatar(current_user: User = Depends(get_current_user)):
    """Serve the authenticated user's uploaded profile picture."""
    settings = get_settings()
    avatars_dir = (Path(settings.upload_dir) / "avatars").resolve()
    if not avatars_dir.exists():
        raise HTTPException(status_code=404, detail="No profile picture uploaded.")
    prefix = f"{current_user.id}_"
    for p in avatars_dir.iterdir():
        if p.is_file() and p.name.startswith(prefix):
            resolved = p.resolve()
            if resolved.parent == avatars_dir:
                return FileResponse(resolved)
    raise HTTPException(status_code=404, detail="No profile picture uploaded.")


@users_router.delete("/me/avatar", response_model=UserProfileResponse)
def delete_my_avatar(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> UserProfileResponse:
    """Delete the user's stored profile picture and restore default avatar."""
    settings = get_settings()
    avatars_dir = Path(settings.upload_dir) / "avatars"
    _delete_existing_user_avatars(avatars_dir, current_user.id)

    profile = current_user.profile
    if profile is not None:
        profile.profile_image_url = None
    log_activity(
        db,
        user_id=current_user.id,
        action_type="AVATAR_REMOVED",
        description="Removed profile picture",
        entity_type="profile",
        entity_id=str(current_user.id),
    )
    db.commit()
    db.refresh(current_user)
    if profile is not None:
        db.refresh(profile)
    return _serialize_user(current_user, profile)
