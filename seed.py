#!/usr/bin/env python3
# seed.py  —  run once to populate demo users and sample records
# Usage: python seed.py

import uuid
import random
import sys
from datetime import date, timedelta
from passlib.context import CryptContext

# Make sure app package is importable
sys.path.insert(0, ".")

from app.utils.db import init_db, get_connection

pwd_ctx = CryptContext(schemes=["bcrypt"], deprecated="auto")

init_db()

# ── Wipe existing data ────────────────────────────────────────────────────────
with get_connection() as conn:
    conn.execute("DELETE FROM records")
    conn.execute("DELETE FROM users")
    conn.commit()

# ── Users ─────────────────────────────────────────────────────────────────────
USERS = [
    {"id": str(uuid.uuid4()), "name": "Admin User",    "email": "admin@demo.com",   "password": "admin123",   "role": "admin"},
    {"id": str(uuid.uuid4()), "name": "Ana Analyst",   "email": "analyst@demo.com", "password": "analyst123", "role": "analyst"},
    {"id": str(uuid.uuid4()), "name": "Vikram Viewer", "email": "viewer@demo.com",  "password": "viewer123",  "role": "viewer"},
]

with get_connection() as conn:
    for u in USERS:
        conn.execute(
            "INSERT INTO users (id, name, email, password, role) VALUES (?,?,?,?,?)",
            (u["id"], u["name"], u["email"], pwd_ctx.hash(u["password"]), u["role"]),
        )
    conn.commit()

print("✅  Users created:")
for u in USERS:
    print(f"     {u['role'].ljust(8)} | {u['email'].ljust(22)} | password: {u['password']}")

# ── Financial Records ─────────────────────────────────────────────────────────
admin_id   = USERS[0]["id"]
analyst_id = USERS[1]["id"]

INCOME_CATS  = ["Salary", "Freelance", "Investment", "Bonus", "Rental Income"]
EXPENSE_CATS = ["Rent", "Food", "Transport", "Utilities", "Healthcare", "Entertainment", "Shopping"]

def rand_date(days_back: int) -> str:
    return str(date.today() - timedelta(days=random.randint(0, days_back)))

# Fixed anchor records for predictable summaries
records = [
    (admin_id,   85000,  "income",  "Salary",        "2025-01-15", "January salary"),
    (admin_id,   22000,  "expense", "Rent",           "2025-01-05", "Monthly rent"),
    (admin_id,   12000,  "income",  "Freelance",      "2025-02-10", "Client project"),
    (analyst_id, 55000,  "income",  "Salary",         "2025-01-15", "January salary"),
    (analyst_id, 1800,   "expense", "Food",           "2025-01-20", "Groceries"),
    (analyst_id, 3500,   "expense", "Transport",      "2025-01-25", "Monthly commute"),
]

# Random records for variety and trend data
for _ in range(44):
    rec_type = random.choice(["income", "expense", "expense"])  # expenses more common
    user_id  = random.choice([admin_id, analyst_id])
    cats     = INCOME_CATS if rec_type == "income" else EXPENSE_CATS
    amount   = round(random.uniform(500, 15000 if rec_type == "income" else 5000), 2)
    records.append((user_id, amount, rec_type, random.choice(cats), rand_date(180), None))

with get_connection() as conn:
    for r in records:
        conn.execute(
            "INSERT INTO records (id, user_id, amount, type, category, date, notes) VALUES (?,?,?,?,?,?,?)",
            (str(uuid.uuid4()), *r),
        )
    conn.commit()

print(f"✅  {len(records)} financial records created\n")
print("🚀  Start the server:")
print("     uvicorn app.main:app --reload")
print("\n📖  API docs open in browser:")
print("     http://localhost:8000/docs\n")
