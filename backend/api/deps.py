"""Dependency injections for API endpoints."""
from typing import Optional
from fastapi import Depends, HTTPException, status, Header
from sqlalchemy.orm import Session

from database.session import get_db
from database.models import UserModel
from database import crud
from backend.core.config import settings
from backend.core.security import decode_access_token


def get_settings():
    return settings


def get_current_user(
    authorization: Optional[str] = Header(None, alias="Authorization"),
    db: Session = Depends(get_db),
) -> UserModel:
    """Dependency that authenticates and returns the current user from Bearer JWT."""
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials or token expired.",
        headers={"WWW-Authenticate": "Bearer"},
    )

    if not authorization or not authorization.startswith("Bearer "):
        raise credentials_exception

    token = authorization.split(" ", 1)[1].strip()
    payload = decode_access_token(token)
    if not payload:
        raise credentials_exception

    user_id = payload.get("sub")
    if not user_id:
        raise credentials_exception

    user = crud.get_user_by_id(db, user_id)
    if not user or not user.is_active:
        raise credentials_exception

    return user


def get_optional_current_user(
    authorization: Optional[str] = Header(None, alias="Authorization"),
    db: Session = Depends(get_db),
) -> Optional[UserModel]:
    """Dependency that returns the current user if authenticated, or None if anonymous."""
    if not authorization or not authorization.startswith("Bearer "):
        return None

    try:
        token = authorization.split(" ", 1)[1].strip()
        payload = decode_access_token(token)
        if not payload:
            return None

        user_id = payload.get("sub")
        if not user_id:
            return None

        user = crud.get_user_by_id(db, user_id)
        if not user or not user.is_active:
            return None

        return user
    except Exception:
        return None


__all__ = ["get_db", "get_settings", "get_current_user", "get_optional_current_user"]
