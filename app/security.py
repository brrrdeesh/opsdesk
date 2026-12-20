"""Password hashing and short-lived signed access tokens."""
import hashlib
import hmac
import os
import secrets
from datetime import datetime, timedelta, timezone
import jwt

SECRET = os.getenv("JWT_SECRET") or secrets.token_urlsafe(48)
if os.getenv("APP_ENV") == "production" and len(os.getenv("JWT_SECRET", "")) < 32:
    raise RuntimeError("Set JWT_SECRET to at least 32 random characters in production.")

def hash_password(password):
    salt = secrets.token_bytes(16)
    key = hashlib.scrypt(password.encode(), salt=salt, n=16384, r=8, p=1, dklen=32)
    return f"{salt.hex()}:{key.hex()}"

def verify_password(password, stored):
    try:
        salt, expected = stored.split(":")
        key = hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt), n=16384, r=8, p=1, dklen=32)
        return hmac.compare_digest(key.hex(), expected)
    except (ValueError, TypeError):
        return False

def issue_token(user_id):
    now = datetime.now(timezone.utc)
    return jwt.encode({"sub": user_id, "iat": now, "exp": now + timedelta(hours=2), "iss": "opsdesk"}, SECRET, algorithm="HS256")

def read_token(token):
    return jwt.decode(token, SECRET, algorithms=["HS256"], issuer="opsdesk", options={"require": ["exp", "iat", "sub", "iss"]})["sub"]
