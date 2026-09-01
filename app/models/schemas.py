# app/models/schemas.py
# Pydantic v2 schemas — used for request validation and response shaping.

from __future__ import annotations
from datetime import date
from typing import Optional, Literal
from pydantic import BaseModel, EmailStr, Field, field_validator
import re


# ── Auth ──────────────────────────────────────────────────────────────────────

class RegisterRequest(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    email: EmailStr
    password: str = Field(min_length=6, max_length=100)
    role: Literal["viewer", "analyst", "admin"] = "viewer"


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class TokenResponse(BaseModel):
    token: str
    user: UserOut


# ── Users ─────────────────────────────────────────────────────────────────────

class UserOut(BaseModel):
    id: str
    name: str
    email: str
    role: str
    status: str
    created_at: str
    updated_at: str


class UserCreate(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    email: EmailStr
    password: str = Field(min_length=6, max_length=100)
    role: Literal["viewer", "analyst", "admin"] = "viewer"


class UserUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=100)
    role: Optional[Literal["viewer", "analyst", "admin"]] = None
    status: Optional[Literal["active", "inactive"]] = None


# ── Records ───────────────────────────────────────────────────────────────────

class RecordCreate(BaseModel):
    amount: float = Field(gt=0, description="Must be a positive number")
    type: Literal["income", "expense"]
    category: str = Field(min_length=1, max_length=100)
    date: date
    notes: Optional[str] = Field(default=None, max_length=500)


class RecordUpdate(BaseModel):
    amount: Optional[float] = Field(default=None, gt=0)
    type: Optional[Literal["income", "expense"]] = None
    category: Optional[str] = Field(default=None, min_length=1, max_length=100)
    date: Optional[date] = None
    notes: Optional[str] = Field(default=None, max_length=500)


class RecordOut(BaseModel):
    id: str
    user_id: str
    user_name: Optional[str] = None
    amount: float
    type: str
    category: str
    date: str
    notes: Optional[str]
    created_at: str
    updated_at: str


# ── Shared ────────────────────────────────────────────────────────────────────

class PaginationMeta(BaseModel):
    total: int
    page: int
    limit: int
    pages: int


class MessageResponse(BaseModel):
    message: str
