"""Core security, password hashing, and JWT token management for AI Event Planner."""
import base64
import hashlib
import hmac
import json
import logging
import secrets
from datetime import datetime, timedelta, timezone
from typing import Optional, Dict, Any

import bcrypt
from backend.core.config import settings

logger = logging.getLogger(__name__)


# -----------------------------------------------------------------------------
# Password Hashing & Verification (bcrypt)
# -----------------------------------------------------------------------------

def hash_password(password: str) -> str:
    """Hash a plain text password using salted bcrypt."""
    pw_bytes = password.encode("utf-8")
    salt = bcrypt.gensalt()
    return bcrypt.hashpw(pw_bytes, salt).decode("utf-8")


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify a plain text password against a stored bcrypt hash."""
    try:
        return bcrypt.checkpw(plain_password.encode("utf-8"), hashed_password.encode("utf-8"))
    except Exception as exc:
        logger.warning("Password verification check error: %s", exc)
        return False


# -----------------------------------------------------------------------------
# Standard RFC 7519 HS256 JWT Token Implementation
# -----------------------------------------------------------------------------

def _b64url_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).decode("utf-8").rstrip("=")


def _b64url_decode(data: str) -> bytes:
    padding = 4 - (len(data) % 4)
    if padding and padding < 4:
        data += "=" * padding
    return base64.urlsafe_b64decode(data)


def create_access_token(data: Dict[str, Any], expires_delta: Optional[timedelta] = None) -> str:
    """Create a cryptographically signed RFC 7519 HS256 JWT token."""
    to_encode = data.copy()
    now = datetime.now(timezone.utc)
    if expires_delta:
        expire = now + expires_delta
    else:
        expire = now + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)

    to_encode.update({
        "exp": int(expire.timestamp()),
        "iat": int(now.timestamp()),
    })

    header = {"alg": "HS256", "typ": "JWT"}
    header_bytes = json.dumps(header, separators=(",", ":")).encode("utf-8")
    payload_bytes = json.dumps(to_encode, separators=(",", ":")).encode("utf-8")

    header_b64 = _b64url_encode(header_bytes)
    payload_b64 = _b64url_encode(payload_bytes)

    signing_input = f"{header_b64}.{payload_b64}".encode("utf-8")
    secret_bytes = settings.JWT_SECRET.encode("utf-8")
    signature = hmac.new(secret_bytes, signing_input, hashlib.sha256).digest()
    sig_b64 = _b64url_encode(signature)

    return f"{header_b64}.{payload_b64}.{sig_b64}"


def decode_access_token(token: str) -> Optional[Dict[str, Any]]:
    """Verify signature, expiration, and decode claims of an HS256 JWT token."""
    try:
        parts = token.strip().split(".")
        if len(parts) != 3:
            return None

        header_b64, payload_b64, sig_b64 = parts
        signing_input = f"{header_b64}.{payload_b64}".encode("utf-8")
        secret_bytes = settings.JWT_SECRET.encode("utf-8")

        expected_sig = hmac.new(secret_bytes, signing_input, hashlib.sha256).digest()
        provided_sig = _b64url_decode(sig_b64)

        # Timing-safe comparison to prevent timing side-channel attacks
        if not hmac.compare_digest(expected_sig, provided_sig):
            return None

        payload_bytes = _b64url_decode(payload_b64)
        payload = json.loads(payload_bytes.decode("utf-8"))

        # Verify expiration
        exp = payload.get("exp")
        if exp is not None:
            now_ts = int(datetime.now(timezone.utc).timestamp())
            if now_ts > exp:
                return None  # Token expired

        return payload
    except Exception as exc:
        logger.debug("Failed to decode token: %s", exc)
        return None


def generate_secure_reset_token() -> str:
    """Generate a single-use cryptographically random token for password resets."""
    return secrets.token_urlsafe(32)


def hash_reset_token(token: str) -> str:
    """Hash a password-reset token with SHA-256 before database storage or lookup."""
    return hashlib.sha256(token.strip().encode("utf-8")).hexdigest()


def deliver_password_reset_token(recipient_email: str, reset_token: str) -> bool:
    """Deliver a password reset token securely via SMTP when configured.

    Never logs the raw reset token or SMTP credentials.
    Returns True if delivered via SMTP, False if SMTP is not configured or delivery failed.
    """
    if not settings.SMTP_HOST:
        if settings.is_production:
            logger.warning("Password reset requested but SMTP_HOST is not configured in production.")
        else:
            logger.info("SMTP_HOST not configured; skipping outbound password-reset email in non-production mode.")
        return False

    import smtplib
    from email.message import EmailMessage

    msg = EmailMessage()
    sender = settings.SMTP_FROM_EMAIL or settings.SMTP_USER or "no-reply@ai-event-planner.local"
    msg["Subject"] = f"{settings.APP_NAME} — Password Reset Instructions"
    msg["From"] = sender
    msg["To"] = recipient_email

    reset_url_base = settings.PASSWORD_RESET_URL_BASE
    if reset_url_base:
        sep = "&" if "?" in reset_url_base else "?"
        reset_instruction = f"Reset your password using this link: {reset_url_base}{sep}token={reset_token}\n"
    else:
        reset_instruction = f"Your single-use password reset token is:\n\n{reset_token}\n"

    msg.set_content(
        "Hello,\n\n"
        "A password reset was requested for your account. This token expires in 30 minutes.\n\n"
        f"{reset_instruction}\n"
        "If you did not request this change, please ignore this email.\n"
    )

    try:
        with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=10) as server:
            if settings.SMTP_USE_TLS:
                server.starttls()
            if settings.SMTP_USER and settings.SMTP_PASSWORD:
                server.login(settings.SMTP_USER, settings.SMTP_PASSWORD)
            server.send_message(msg)
        logger.info("Password reset email delivered successfully via SMTP.")
        return True
    except Exception as exc:
        logger.error("SMTP password reset delivery failed (%s).", type(exc).__name__)
        return False
