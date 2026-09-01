# app/routes/auth.py

from fastapi import APIRouter, HTTPException, Request
from passlib.context import CryptContext
from slowapi import Limiter
from slowapi.util import get_remote_address

from app.middleware.auth import CurrentUser, create_token
from app.models.schemas import LoginRequest, RegisterRequest, TokenResponse, UserOut
from app.utils.db import get_connection
import uuid

router  = APIRouter(prefix="/auth", tags=["Auth"])
pwd_ctx = CryptContext(schemes=["bcrypt"], deprecated="auto")
limiter = Limiter(key_func=get_remote_address)


@router.post("/register", response_model=TokenResponse, status_code=201)
@limiter.limit("10/minute")
def register(request: Request, body: RegisterRequest):
    with get_connection() as conn:
        existing = conn.execute("SELECT id FROM users WHERE email = ?", (body.email,)).fetchone()
        if existing:
            raise HTTPException(status_code=409, detail="Email already registered")

        user_id = str(uuid.uuid4())
        hashed  = pwd_ctx.hash(body.password)

        conn.execute(
            "INSERT INTO users (id, name, email, password, role) VALUES (?,?,?,?,?)",
            (user_id, body.name, body.email, hashed, body.role),
        )
        conn.commit()

        user = dict(conn.execute(
            "SELECT id, name, email, role, status, created_at, updated_at FROM users WHERE id = ?",
            (user_id,)
        ).fetchone())

    token = create_token(user_id, body.role)
    return TokenResponse(token=token, user=UserOut(**user))


@router.post("/login", response_model=TokenResponse)
@limiter.limit("10/minute")
def login(request: Request, body: LoginRequest):
    with get_connection() as conn:
        row = conn.execute("SELECT * FROM users WHERE email = ?", (body.email,)).fetchone()

    if not row:
        raise HTTPException(status_code=401, detail="Invalid credentials")

    user = dict(row)
    if user["status"] == "inactive":
        raise HTTPException(status_code=403, detail="Account is inactive")
    if not pwd_ctx.verify(body.password, user["password"]):
        raise HTTPException(status_code=401, detail="Invalid credentials")

    token = create_token(user["id"], user["role"])
    return TokenResponse(
        token=token,
        user=UserOut(**{k: v for k, v in user.items() if k != "password"}),
    )


@router.get("/me", response_model=UserOut)
def me(current_user: CurrentUser):
    with get_connection() as conn:
        row = conn.execute(
            "SELECT id, name, email, role, status, created_at, updated_at FROM users WHERE id = ?",
            (current_user["id"],)
        ).fetchone()
    return UserOut(**dict(row))
