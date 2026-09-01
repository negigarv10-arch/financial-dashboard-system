# app/routes/dashboard.py
# Aggregation and analytics endpoints for the finance dashboard.

from typing import Optional
from datetime import date
from fastapi import APIRouter, Query

from app.middleware.auth import CurrentUser
from app.utils.db import get_connection

router = APIRouter(prefix="/dashboard", tags=["Dashboard"])


def _scope(user: dict) -> tuple[str, list]:
    """Build a WHERE clause scoped to what the current user can see."""
    if user["role"] in ("admin", "analyst"):
        return "is_deleted = 0", []
    return "is_deleted = 0 AND user_id = ?", [user["id"]]


@router.get("/summary")
def summary(current_user: CurrentUser):
    """Total income, expenses, net balance, and record count."""
    w, p = _scope(current_user)
    with get_connection() as conn:
        row = conn.execute(
            f"""SELECT
                  COALESCE(SUM(CASE WHEN type='income'  THEN amount END), 0) AS total_income,
                  COALESCE(SUM(CASE WHEN type='expense' THEN amount END), 0) AS total_expense,
                  COUNT(*) AS record_count
                FROM records WHERE {w}""",
            p,
        ).fetchone()

    row = dict(row)
    row["net_balance"] = row["total_income"] - row["total_expense"]
    return {"data": row}


@router.get("/categories")
def by_category(
    current_user: CurrentUser,
    type: Optional[str] = Query(default=None, description="income or expense"),
):
    """Category-wise breakdown of income and expenses."""
    w, p = _scope(current_user)
    extra, ep = "", []
    if type:
        extra, ep = "AND type = ?", [type]

    with get_connection() as conn:
        rows = conn.execute(
            f"""SELECT category, type, SUM(amount) AS total, COUNT(*) AS count
                FROM records
                WHERE {w} {extra}
                GROUP BY category, type
                ORDER BY total DESC""",
            p + ep,
        ).fetchall()

    return {"data": [dict(r) for r in rows]}


@router.get("/monthly")
def monthly(
    current_user: CurrentUser,
    year: int = Query(default=date.today().year, description="4-digit year, e.g. 2025"),
):
    """Month-by-month income and expense totals for a given year."""
    w, p = _scope(current_user)
    with get_connection() as conn:
        rows = conn.execute(
            f"""SELECT
                  strftime('%Y-%m', date) AS month,
                  type,
                  SUM(amount) AS total,
                  COUNT(*)    AS count
                FROM records
                WHERE {w} AND strftime('%Y', date) = ?
                GROUP BY month, type
                ORDER BY month ASC""",
            p + [str(year)],
        ).fetchall()

    return {"data": [dict(r) for r in rows], "year": year}


@router.get("/weekly")
def weekly(current_user: CurrentUser):
    """Income and expense totals for the last 8 weeks."""
    w, p = _scope(current_user)
    with get_connection() as conn:
        rows = conn.execute(
            f"""SELECT
                  strftime('%Y-W%W', date) AS week,
                  type,
                  SUM(amount) AS total,
                  COUNT(*)    AS count
                FROM records
                WHERE {w} AND date >= date('now', '-56 days')
                GROUP BY week, type
                ORDER BY week ASC""",
            p,
        ).fetchall()

    return {"data": [dict(r) for r in rows]}


@router.get("/recent")
def recent(
    current_user: CurrentUser,
    limit: int = Query(default=10, ge=1, le=50),
):
    """Most recent N financial records."""
    w, p = _scope(current_user)
    with get_connection() as conn:
        rows = conn.execute(
            f"""SELECT r.*, u.name AS user_name
                FROM records r
                LEFT JOIN users u ON r.user_id = u.id
                WHERE {w}
                ORDER BY r.date DESC, r.created_at DESC
                LIMIT ?""",
            p + [limit],
        ).fetchall()

    return {"data": [dict(r) for r in rows]}
