# app/middleware/auth.py
# JWT creation, verification, and FastAPI dependency injectors for auth + roles.

from datetime import datetime, timedelta, timezone
from typing import Annotated

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import JWTError, jwt

from app.config import settings
from app.utils.db import get_connection

ROLE_LEVELS = {"viewer": 0, "analyst": 1, "admin": 2}

bearer_scheme = HTTPBearer()


# ── Token helpers ──────────────────────────────────────────────────────────────

def create_token(user_id: str, role: str) -> str:
    expire = datetime.now(timezone.utc) + timedelta(days=settings.JWT_EXPIRE_DAYS)
    payload = {"sub": user_id, "role": role, "exp": expire}
    return jwt.encode(payload, settings.JWT_SECRET, algorithm=settings.JWT_ALGORITHM)


def decode_token(token: str) -> dict:
    try:
        return jwt.decode(token, settings.JWT_SECRET, algorithms=[settings.JWT_ALGORITHM])
    except JWTError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token",
        )


# ── FastAPI dependencies ───────────────────────────────────────────────────────

def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials, Depends(bearer_scheme)],
) -> dict:
    """Dependency: verifies JWT, loads user from DB, attaches to request."""
    payload = decode_token(credentials.credentials)
    user_id = payload.get("sub")

    with get_connection() as conn:
        row = conn.execute(
            "SELECT id, name, email, role, status FROM users WHERE id = ?", (user_id,)
        ).fetchone()

    if not row:
        raise HTTPException(status_code=401, detail="User not found")

    user = dict(row)
    if user["status"] == "inactive":
        raise HTTPException(status_code=403, detail="Account is inactive")

    return user


def require_role(min_role: str):
    """Dependency factory: enforces minimum role level."""
    def checker(current_user: Annotated[dict, Depends(get_current_user)]) -> dict:
        if ROLE_LEVELS.get(current_user["role"], -1) < ROLE_LEVELS[min_role]:
            raise HTTPException(
                status_code=403,
                detail=f"Requires '{min_role}' role or above. Your role: '{current_user['role']}'",
            )
        return current_user
    return checker


# Shorthand dependencies used in routes
CurrentUser = Annotated[dict, Depends(get_current_user)]
AdminUser   = Annotated[dict, Depends(require_role("admin"))]
AnalystUser = Annotated[dict, Depends(require_role("analyst"))]
