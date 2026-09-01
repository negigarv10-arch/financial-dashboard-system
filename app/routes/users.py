# app/routes/users.py
# All endpoints here are admin-only.

from typing import Optional
from fastapi import APIRouter, HTTPException, Query
from passlib.context import CryptContext
import uuid

from app.middleware.auth import AdminUser, CurrentUser
from app.models.schemas import MessageResponse, PaginationMeta, UserCreate, UserOut, UserUpdate
from app.utils.db import get_connection

router  = APIRouter(prefix="/users", tags=["Users"])
pwd_ctx = CryptContext(schemes=["bcrypt"], deprecated="auto")

SAFE = "id, name, email, role, status, created_at, updated_at"


@router.get("/")
def list_users(
    _: AdminUser,
    role:   Optional[str] = None,
    status: Optional[str] = None,
    search: Optional[str] = None,
    page:   int = Query(default=1, ge=1),
    limit:  int = Query(default=20, ge=1, le=100),
):
    where, params = ["1=1"], []
    if role:   where.append("role = ?");                   params.append(role)
    if status: where.append("status = ?");                 params.append(status)
    if search: where.append("(name LIKE ? OR email LIKE ?)"); params += [f"%{search}%", f"%{search}%"]

    w      = " AND ".join(where)
    offset = (page - 1) * limit

    with get_connection() as conn:
        total = conn.execute(f"SELECT COUNT(*) FROM users WHERE {w}", params).fetchone()[0]
        rows  = conn.execute(
            f"SELECT {SAFE} FROM users WHERE {w} ORDER BY created_at DESC LIMIT ? OFFSET ?",
            params + [limit, offset],
        ).fetchall()

    return {
        "data": [dict(r) for r in rows],
        "meta": PaginationMeta(total=total, page=page, limit=limit, pages=-(-total // limit)),
    }


@router.get("/{user_id}", response_model=UserOut)
def get_user(user_id: str, _: AdminUser):
    with get_connection() as conn:
        row = conn.execute(f"SELECT {SAFE} FROM users WHERE id = ?", (user_id,)).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="User not found")
    return UserOut(**dict(row))


@router.post("/", status_code=201)
def create_user(body: UserCreate, _: AdminUser):
    with get_connection() as conn:
        if conn.execute("SELECT id FROM users WHERE email = ?", (body.email,)).fetchone():
            raise HTTPException(status_code=409, detail="Email already in use")

        user_id = str(uuid.uuid4())
        conn.execute(
            "INSERT INTO users (id, name, email, password, role) VALUES (?,?,?,?,?)",
            (user_id, body.name, body.email, pwd_ctx.hash(body.password), body.role),
        )
        conn.commit()
        row = conn.execute(f"SELECT {SAFE} FROM users WHERE id = ?", (user_id,)).fetchone()

    return {"message": "User created", "data": UserOut(**dict(row))}


@router.patch("/{user_id}")
def update_user(user_id: str, body: UserUpdate, current_user: AdminUser):
    # Prevent self-role changes
    if user_id == current_user["id"] and body.role and body.role != current_user["role"]:
        raise HTTPException(status_code=400, detail="Cannot change your own role")

    with get_connection() as conn:
        row = conn.execute(f"SELECT {SAFE} FROM users WHERE id = ?", (user_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="User not found")

        existing = dict(row)
        new_name   = body.name   or existing["name"]
        new_role   = body.role   or existing["role"]
        new_status = body.status or existing["status"]

        conn.execute(
            "UPDATE users SET name=?, role=?, status=?, updated_at=datetime('now') WHERE id=?",
            (new_name, new_role, new_status, user_id),
        )
        conn.commit()
        updated = dict(conn.execute(f"SELECT {SAFE} FROM users WHERE id = ?", (user_id,)).fetchone())

    return {"message": "User updated", "data": UserOut(**updated)}


@router.delete("/{user_id}", response_model=MessageResponse)
def delete_user(user_id: str, current_user: AdminUser):
    if user_id == current_user["id"]:
        raise HTTPException(status_code=400, detail="Cannot deactivate yourself")

    with get_connection() as conn:
        if not conn.execute("SELECT id FROM users WHERE id = ?", (user_id,)).fetchone():
            raise HTTPException(status_code=404, detail="User not found")
        conn.execute(
            "UPDATE users SET status='inactive', updated_at=datetime('now') WHERE id=?",
            (user_id,),
        )
        conn.commit()

    return MessageResponse(message="User deactivated")
