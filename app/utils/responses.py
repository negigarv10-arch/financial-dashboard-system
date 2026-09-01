# app/utils/responses.py
# Consistent response envelope used across all routes.

from typing import Any, Optional


def ok(data: Any = None, message: str = None) -> dict:
    resp = {}
    if message:
        resp["message"] = message
    if data is not None:
        resp["data"] = data
    return resp


def paginated(data: list, total: int, page: int, limit: int) -> dict:
    return {
        "data": data,
        "meta": {
            "total": total,
            "page": page,
            "limit": limit,
            "pages": -(-total // limit),   # ceiling division
        },
    }
