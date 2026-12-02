"""Authentication, JWT cookie session management, and device-token verification for Core Product."""

from datetime import datetime, timedelta, timezone
import hashlib
import hmac
import os
import secrets
from typing import Optional

from fastapi import Depends, Header, HTTPException, Request, Response
import jwt
from sqlalchemy.orm import Session

from backend import models
from backend.database import get_db

JWT_SECRET = os.getenv("SELLFIRST_JWT_SECRET", "dev-sellfirst-jwt-secret-change-in-prod-32bytes")
JWT_ALGORITHM = "HS256"
SESSION_COOKIE_NAME = "sellfirst_session"
SESSION_TTL_HOURS = int(os.getenv("SELLFIRST_SESSION_TTL_HOURS", "168"))


def hash_password(password: str) -> str:
    """Hash a plaintext password using stdlib scrypt with a random 16-byte salt."""
    salt = secrets.token_hex(16)
    digest = hashlib.scrypt(
        password.encode("utf-8"),
        salt=salt.encode("utf-8"),
        n=16384,
        r=8,
        p=1,
        dklen=32,
    ).hex()
    return f"scrypt${salt}${digest}"


def verify_password(password: str, stored_hash: str) -> bool:
    """Constant-time verification of password against stored scrypt hash."""
    try:
        scheme, salt, expected = stored_hash.split("$", 2)
        if scheme != "scrypt":
            return False
        actual = hashlib.scrypt(
            password.encode("utf-8"),
            salt=salt.encode("utf-8"),
            n=16384,
            r=8,
            p=1,
            dklen=32,
        ).hex()
        return hmac.compare_digest(actual, expected)
    except Exception:
        return False


def generate_device_token() -> str:
    """Generate a high-entropy per-vendor hardware API token."""
    return f"sf_dev_{secrets.token_hex(16)}"


def hash_device_token(raw_token: str) -> str:
    """Hash a raw X-Device-Token with SHA-256 for storage/lookup."""
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def create_access_token(vendor_id: str, email: str) -> str:
    """Issue a signed HS256 JWT containing the vendor's tenant ID."""
    now = datetime.now(timezone.utc)
    payload = {
        "sub": vendor_id,
        "email": email,
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(hours=SESSION_TTL_HOURS)).timestamp()),
    }
    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)


def set_session_cookie(response: Response, token: str) -> None:
    """Attach HTTP-only session cookie to response."""
    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=token,
        httponly=True,
        samesite="lax",
        max_age=SESSION_TTL_HOURS * 3600,
        path="/",
    )


def clear_session_cookie(response: Response) -> None:
    """Clear the vendor session cookie."""
    response.delete_cookie(key=SESSION_COOKIE_NAME, path="/")


def _extract_bearer_or_cookie(request: Request) -> Optional[str]:
    cookie_token = request.cookies.get(SESSION_COOKIE_NAME)
    if cookie_token:
        return cookie_token
    auth_header = request.headers.get("Authorization", "")
    if auth_header.startswith("Bearer "):
        return auth_header[7:].strip()
    return None


def get_current_vendor(
    request: Request,
    db: Session = Depends(get_db),
) -> models.Vendor:
    """FastAPI dependency returning the authenticated Vendor or raising HTTP 401."""
    token = _extract_bearer_or_cookie(request)
    if not token:
        raise HTTPException(status_code=401, detail="Authentication required")

    try:
        payload = jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])
        vendor_id = payload.get("sub")
        if not vendor_id:
            raise HTTPException(status_code=401, detail="Invalid session token")
    except jwt.PyJWTError:
        raise HTTPException(status_code=401, detail="Invalid or expired session token")

    vendor = db.query(models.Vendor).filter(models.Vendor.id == vendor_id).first()
    if not vendor:
        raise HTTPException(status_code=401, detail="Vendor account no longer exists")
    return vendor


def get_vendor_by_device_token(
    x_device_token: Optional[str] = Header(None, alias="X-Device-Token"),
    db: Session = Depends(get_db),
) -> models.Vendor:
    """Authenticate an ESP32-CAM / edge node via `X-Device-Token` and resolve its `Vendor`."""
    if not x_device_token:
        raise HTTPException(status_code=401, detail="Missing X-Device-Token header")
    token_hash = hash_device_token(x_device_token.strip())
    vendor = (
        db.query(models.Vendor)
        .filter(models.Vendor.device_token_hash == token_hash)
        .first()
    )
    if not vendor:
        raise HTTPException(status_code=401, detail="Invalid X-Device-Token")
    return vendor
