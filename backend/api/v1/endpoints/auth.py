"""Authentication endpoints: Register, Login, Logout, Profile, and Password Reset."""
import logging
import os
from datetime import datetime, timedelta, timezone
from fastapi import APIRouter, HTTPException, Depends, status
from sqlalchemy.orm import Session

from backend.api.deps import get_db, get_current_user
from backend.core.config import settings
from backend.core.rate_limit import rate_limit
from database.models import UserModel
from database import crud
from backend.core.security import (
    hash_password,
    verify_password,
    create_access_token,
    generate_secure_reset_token,
    hash_reset_token,
    deliver_password_reset_token,
)
from backend.schemas.auth import (
    UserRegisterRequest, UserLoginRequest, UserResponse, TokenResponse,
    ForgotPasswordRequest, ForgotPasswordResponse, ResetPasswordRequest, ChangePasswordRequest
)

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post(
    "/register",
    response_model=TokenResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register a new user account",
    dependencies=[Depends(rate_limit("auth", lambda: settings.RATE_LIMIT_AUTH_MAX))],
)
def register_endpoint(payload: UserRegisterRequest, db: Session = Depends(get_db)):
    """Register a new customer account with full name, email, username, and password."""
    # Check if email is already registered
    existing_email = crud.get_user_by_email(db, payload.email)
    if existing_email:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="An account with this email address already exists.",
        )

    # Check if username is already taken
    existing_username = crud.get_user_by_username(db, payload.username)
    if existing_username:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="This username is already taken. Please choose another.",
        )

    # Hash password with bcrypt
    hashed_pw = hash_password(payload.password)

    user = crud.create_user(db, {
        "full_name": payload.full_name.strip(),
        "email": payload.email.strip().lower(),
        "username": payload.username.strip().lower(),
        "hashed_password": hashed_pw,
        "is_active": True,
    })

    # Generate JWT token
    token = create_access_token({
        "sub": user.id,
        "email": user.email,
        "username": user.username,
    })

    return TokenResponse(
        access_token=token,
        token_type="bearer",
        user=UserResponse.model_validate(user),
    )


@router.post(
    "/login",
    response_model=TokenResponse,
    summary="Sign in with email/username and password",
    dependencies=[Depends(rate_limit("auth", lambda: settings.RATE_LIMIT_AUTH_MAX))],
)
def login_endpoint(payload: UserLoginRequest, db: Session = Depends(get_db)):
    """Authenticate user with email or username and password, returning JWT bearer token."""
    user = crud.get_user_by_email_or_username(db, payload.identifier)
    if not user or not verify_password(payload.password, user.hashed_password):
        # Do not expose whether email exists vs password wrong
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email/username or password.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is deactivated. Please contact support.",
        )

    token = create_access_token({
        "sub": user.id,
        "email": user.email,
        "username": user.username,
    })

    return TokenResponse(
        access_token=token,
        token_type="bearer",
        user=UserResponse.model_validate(user),
    )


@router.get("/me", response_model=UserResponse, summary="Get current authenticated user profile")
def get_current_user_profile(current_user: UserModel = Depends(get_current_user)):
    """Return profile details for the authenticated user."""
    return UserResponse.model_validate(current_user)


@router.post("/logout", summary="Sign out current user")
def logout_endpoint(current_user: UserModel = Depends(get_current_user)):
    """Invalidate user session on client."""
    return {"message": "Logged out successfully", "user_id": current_user.id}


@router.post(
    "/forgot-password",
    response_model=ForgotPasswordResponse,
    summary="Request password reset token",
    dependencies=[Depends(rate_limit("password_reset", lambda: settings.RATE_LIMIT_RESET_MAX))],
)
def forgot_password_endpoint(payload: ForgotPasswordRequest, db: Session = Depends(get_db)):
    """Initiate password reset flow and deliver reset token via configured out-of-band channel.

    Never exposes reset tokens in production HTTP responses or application logs.
    """
    generic_message = "If this email is registered in our system, password reset instructions have been sent."
    user = crud.get_user_by_email(db, payload.email)
    if not user:
        return ForgotPasswordResponse(message=generic_message, reset_token=None)

    raw_reset_token = generate_secure_reset_token()
    token_hash = hash_reset_token(raw_reset_token)
    expires_at = datetime.now(timezone.utc) + timedelta(minutes=30)
    crud.set_reset_token(db, user.id, token_hash, expires_at)

    deliver_password_reset_token(user.email, raw_reset_token)
    logger.info("Password reset initiated for user_id=%s (expires in 30m)", user.id)

    expose_test_token = (
        not settings.is_production
        and (
            "PYTEST_CURRENT_TEST" in os.environ
            or os.getenv("ALLOW_DEV_RESET_TOKEN_RESPONSE", "").strip().lower() == "true"
        )
    )
    return ForgotPasswordResponse(
        message=generic_message,
        reset_token=raw_reset_token if expose_test_token else None,
    )


@router.post(
    "/reset-password",
    summary="Reset password using reset token",
    dependencies=[Depends(rate_limit("password_reset", lambda: settings.RATE_LIMIT_RESET_MAX))],
)
def reset_password_endpoint(payload: ResetPasswordRequest, db: Session = Depends(get_db)):
    """Reset account password with a valid, time-limited reset token."""
    token_hash = hash_reset_token(payload.token)
    user = crud.get_user_by_reset_token(db, token_hash)
    if not user or not user.reset_token_expires_at:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or unrecognized password reset token.",
        )

    # Check expiration (ensure comparison is timezone-aware UTC)
    expires_at = user.reset_token_expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)

    if datetime.now(timezone.utc) > expires_at:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Password reset token has expired. Please request a new one.",
        )

    new_hash = hash_password(payload.new_password)
    crud.update_user_password(db, user.id, new_hash)
    logger.info("Password successfully reset for user_id=%s", user.id)

    return {"message": "Password has been successfully reset. You can now log in with your new password."}


@router.post("/change-password", summary="Change password for authenticated user")
def change_password_endpoint(
    payload: ChangePasswordRequest,
    current_user: UserModel = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Change password for the logged-in user verifying existing password."""
    if not verify_password(payload.current_password, current_user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Current password is incorrect.",
        )

    new_hash = hash_password(payload.new_password)
    crud.update_user_password(db, current_user.id, new_hash)
    return {"message": "Password changed successfully."}
