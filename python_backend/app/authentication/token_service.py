import secrets
import string
import uuid
from datetime import datetime, timedelta, timezone
from typing import Dict, Any, Optional
import jwt
from app.config.settings import settings

ALGORITHM = settings.ALGORITHM
SECRET_KEY = settings.SECRET_KEY

def create_access_token(data: Dict[str, Any], expires_delta: Optional[timedelta] = None) -> str:
    """Create a signed short-lived JWT access token."""
    to_encode = data.copy()
    now = datetime.now(timezone.utc)
    if expires_delta:
        expire = now + expires_delta
    else:
        expire = now + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)

    to_encode.update({
        "exp": expire,
        "iat": now,
        "jti": str(uuid.uuid4())
    })
    return jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)

def create_device_token(user_id: str, device_id: str, expires_days: int = 30) -> str:
    """Create a scoped JWT token for Android companion device communication."""
    now = datetime.now(timezone.utc)
    expire = now + timedelta(days=expires_days)
    payload = {
        "sub": user_id,
        "device_id": device_id,
        "role": "DEVICE",
        "token_type": "device",
        "exp": expire,
        "iat": now,
        "jti": str(uuid.uuid4())
    }
    return jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)

def decode_token(token: str) -> Dict[str, Any]:
    """Decode and verify signature and expiration of a JWT token."""
    try:
        return jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
    except jwt.ExpiredSignatureError:
        raise ValueError("Token has expired.")
    except jwt.InvalidTokenError as e:
        raise ValueError(f"Invalid token: {str(e)}")

def generate_refresh_token_string() -> str:
    """Generate a high-entropy cryptographically secure refresh token string."""
    return secrets.token_hex(32)

def generate_pairing_code_string(length: int = 6) -> str:
    """Generate a single-use 6-digit numerical pairing code."""
    digits = string.digits
    return "".join(secrets.choice(digits) for _ in range(length))
