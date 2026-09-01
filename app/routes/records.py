# app/routes/records.py
# Financial records CRUD — filtering, pagination, soft-delete, search.

from typing import Literal, Optional
from fastapi import APIRouter, HTTPException, Query
import uuid

from app.middleware.auth import AnalystUser, CurrentUser
from app.models.schemas import MessageResponse, PaginationMeta, RecordCreate, RecordOut, RecordUpdate
from app.utils.db import get_connection

router = APIRouter(prefix="/records", tags=["Records"])


def _get_record_or_404(conn, record_id: str) -> dict:
    row = conn.execute(
        "SELECT * FROM records WHERE id = ? AND is_deleted = 0", (record_id,)
    ).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Record not found")
    return dict(row)


def _assert_access(record: dict, user: dict) -> None:
    """Non-admins can only touch their own records."""
    if user["role"] != "admin" and record["user_id"] != user["id"]:
        raise HTTPException(status_code=403, detail="Access denied")


@router.get("/")
def list_records(
    current_user: CurrentUser,
    type:     Optional[Literal["income", "expense"]] = None,
    category: Optional[str] = None,
    from_date:Optional[str] = Query(default=None, alias="from"),
    to_date:  Optional[str] = Query(default=None, alias="to"),
    search:   Optional[str] = None,
    sort:     Literal["date", "amount", "created_at"] = "date",
    order:    Literal["asc", "desc"] = "desc",
    page:     int = Query(default=1, ge=1),
    limit:    int = Query(default=20, ge=1, le=100),
):
    where, params = ["r.is_deleted = 0"], []

    # Viewers and analysts see only their own records; admins see all
    if current_user["role"] != "admin":
        where.append("r.user_id = ?")
        params.append(current_user["id"])

    if type:      where.append("r.type = ?");                       params.append(type)
    if category:  where.append("r.category LIKE ?");                params.append(f"%{category}%")
    if from_date: where.append("r.date >= ?");                      params.append(from_date)
    if to_date:   where.append("r.date <= ?");                      params.append(to_date)
    if search:    where.append("(r.notes LIKE ? OR r.category LIKE ?)"); params += [f"%{search}%", f"%{search}%"]

    w      = " AND ".join(where)
    dir_   = "ASC" if order == "asc" else "DESC"
    offset = (page - 1) * limit

    with get_connection() as conn:
        total = conn.execute(
            f"SELECT COUNT(*) FROM records r WHERE {w}", params
        ).fetchone()[0]

        rows = conn.execute(
            f"""SELECT r.*, u.name AS user_name
                FROM records r
                LEFT JOIN users u ON r.user_id = u.id
                WHERE {w}
                ORDER BY r.{sort} {dir_}
                LIMIT ? OFFSET ?""",
            params + [limit, offset],
        ).fetchall()

    return {
        "data": [dict(r) for r in rows],
        "meta": PaginationMeta(total=total, page=page, limit=limit, pages=-(-total // limit)),
    }


@router.get("/{record_id}")
def get_record(record_id: str, current_user: CurrentUser):
    with get_connection() as conn:
        record = _get_record_or_404(conn, record_id)
    _assert_access(record, current_user)
    return {"data": record}


@router.post("/", status_code=201)
def create_record(body: RecordCreate, current_user: AnalystUser):
    record_id = str(uuid.uuid4())
    with get_connection() as conn:
        conn.execute(
            "INSERT INTO records (id, user_id, amount, type, category, date, notes) VALUES (?,?,?,?,?,?,?)",
            (record_id, current_user["id"], body.amount, body.type,
             body.category, str(body.date), body.notes),
        )
        conn.commit()
        record = dict(conn.execute("SELECT * FROM records WHERE id = ?", (record_id,)).fetchone())

    return {"message": "Record created", "data": record}


@router.patch("/{record_id}")
def update_record(record_id: str, body: RecordUpdate, current_user: AnalystUser):
    with get_connection() as conn:
        record = _get_record_or_404(conn, record_id)
        _assert_access(record, current_user)

        new_amount   = body.amount   if body.amount   is not None else record["amount"]
        new_type     = body.type     or record["type"]
        new_category = body.category or record["category"]
        new_date     = str(body.date) if body.date else record["date"]
        new_notes    = body.notes    if body.notes    is not None else record["notes"]

        conn.execute(
            """UPDATE records
               SET amount=?, type=?, category=?, date=?, notes=?, updated_at=datetime('now')
               WHERE id=?""",
            (new_amount, new_type, new_category, new_date, new_notes, record_id),
        )
        conn.commit()
        updated = dict(conn.execute("SELECT * FROM records WHERE id = ?", (record_id,)).fetchone())

    return {"message": "Record updated", "data": updated}


@router.delete("/{record_id}", response_model=MessageResponse)
def delete_record(record_id: str, current_user: AnalystUser):
    with get_connection() as conn:
        record = _get_record_or_404(conn, record_id)
        _assert_access(record, current_user)

        # Soft delete — preserves data for audit/analytics
        conn.execute(
            "UPDATE records SET is_deleted=1, updated_at=datetime('now') WHERE id=?",
            (record_id,),
        )
        conn.commit()

    return MessageResponse(message="Record deleted")
