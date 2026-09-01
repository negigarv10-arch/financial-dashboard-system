from contextlib import asynccontextmanager
from datetime import datetime, timezone

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.util import get_remote_address

from app.config import settings
from app.routes import auth, dashboard, records, users
from app.utils.db import init_db


limiter = Limiter(key_func=get_remote_address, default_limits=["200/15minute"])


# app lifespann
@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    print(f"\n🚀  {settings.APP_NAME} v{settings.VERSION}")
    print("   Docs:   http://localhost:8000/docs")
    print("   ReDoc:  http://localhost:8000/redoc")
    print("   Health: http://localhost:8000/health\n")
    yield   # app runs here



app = FastAPI(
    title=settings.APP_NAME,
    version=settings.VERSION,
    description=(
        "Role-based finance dashboard backend.\n\n"
        "**Roles:** `viewer` (read-only) · `analyst` (create/edit records) · `admin` (full access)\n\n"
        "Use `POST /api/auth/login` to get a token, then click **Authorize** above."
    ),
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],        
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

@app.exception_handler(RequestValidationError)
async def validation_error(request: Request, exc: RequestValidationError):
    """Turn Pydantic's verbose 422 into a clean, readable error list."""
    details = [
        f"{' → '.join(str(l) for l in e['loc'] if l != 'body')}: {e['msg']}"
        for e in exc.errors()
    ]
    return JSONResponse(
        status_code=422,
        content={"error": "Validation failed", "details": details},
    )
@app.exception_handler(Exception)
async def generic_error(request: Request, exc: Exception):
    return JSONResponse(status_code=500, content={"error": "Internal server error"})
# routers
PREFIX = "/api"
app.include_router(auth.router,      prefix=PREFIX)
app.include_router(users.router,     prefix=PREFIX)
app.include_router(records.router,   prefix=PREFIX)
app.include_router(dashboard.router, prefix=PREFIX)

@app.get("/health", tags=["Health"])
def health():
    return {"status": "ok", "time": datetime.now(timezone.utc).isoformat()}
