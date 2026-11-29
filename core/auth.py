# core/auth.py
import datetime
import hashlib
import hmac
import os
from pathlib import Path
from typing import Optional

import bcrypt
import jwt


def load_project_env() -> None:
    """Load key=value pairs from the repository .env file without overriding real env vars."""
    env_path = Path(__file__).resolve().parent.parent / ".env"
    if not env_path.exists():
        return
    try:
        for raw_line in env_path.read_text(encoding="utf-8").splitlines():
            line = raw_line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            key = k.strip()
            val = v.strip().strip('"').strip("'")
            if key and key not in os.environ:
                os.environ[key] = val
    except Exception:
        pass


load_project_env()

# ── JWT Secret ───────────────────────────────────────────────────────────────────
# Fail-closed in production (Render / VPROF_ENV=production) if JWT_SECRET is missing or weak!
_DEV_FALLBACK_SECRET = "dev-only-change-before-production-do-not-use-in-prod"
JWT_SECRET = os.environ.get("JWT_SECRET", _DEV_FALLBACK_SECRET)
JWT_ALGORITHM = "HS256"


def _is_production() -> bool:
    return (
        os.environ.get("VPROF_ENV", "").strip().lower() == "production"
        or os.environ.get("RENDER", "").strip().lower() == "true"
    )


def get_jwt_secret() -> str:
    sec = os.environ.get("JWT_SECRET", JWT_SECRET).strip()
    if _is_production() and (not sec or sec == _DEV_FALLBACK_SECRET or len(sec) < 24):
        raise RuntimeError(
            "FATAL SECURITY ERROR: Strong JWT_SECRET (>=24 chars) is mandatory in production."
        )
    return sec


def sign_unsubscribe_token(user_id: str) -> str:
    """Generates a deterministic HMAC-SHA256 signature for 1-click per-user email unsubscribe."""
    sec = get_jwt_secret().encode("utf-8")
    return hmac.new(sec, f"unsub:{user_id}".encode("utf-8"), hashlib.sha256).hexdigest()[:32]


def verify_unsubscribe_token(user_id: str, sig: str) -> bool:
    if not user_id or not sig:
        return False
    expected = sign_unsubscribe_token(user_id)
    return hmac.compare_digest(expected, sig.strip())


def hash_password(password: str) -> str:
    salt = bcrypt.gensalt()
    return bcrypt.hashpw(password.encode("utf-8"), salt).decode("utf-8")


def verify_password(password: str, hashed: str) -> bool:
    try:
        return bcrypt.checkpw(password.encode("utf-8"), hashed.encode("utf-8"))
    except Exception:
        return False


def create_access_token(
    user_id: str,
    email: str,
    role: str = "FREE",
    expires_delta_days: int = 7,
) -> str:
    norm_role = (role or "FREE").upper()
    if norm_role == "USER":
        norm_role = "FREE"
    payload = {
        "user_id": user_id,
        "email": email,
        "role": norm_role,
        "exp": datetime.datetime.now(datetime.timezone.utc)
        + datetime.timedelta(days=expires_delta_days),
    }
    return jwt.encode(payload, get_jwt_secret(), algorithm=JWT_ALGORITHM)


def decode_access_token(token: Optional[str]) -> Optional[dict]:
    """Decodes JWT access token. Returns payload dict if valid, or None."""
    if not token:
        return None
    try:
        raw = token.strip()
        if raw.lower().startswith("bearer "):
            raw = raw[7:].strip()
        payload = jwt.decode(raw, get_jwt_secret(), algorithms=[JWT_ALGORITHM])
        return payload
    except (jwt.ExpiredSignatureError, jwt.InvalidTokenError):
        return None
