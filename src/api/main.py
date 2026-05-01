"""FastAPI control plane — application entrypoint."""

from __future__ import annotations

import logging
import os
import time

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from .db.database import engine
from .db.schema import Base
from .routers import evaluate, audit, policies
from .routers import approval as approval_router


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-8s  %(name)s  %(message)s",
)
logger = logging.getLogger("suraksha.api")

API_KEY = os.getenv("SURAKSHA_API_KEY", "dev-key")

app = FastAPI(
    title="Suraksha Control Plane",
    description="AI agent trust layer — intercept, evaluate, and govern autonomous agent actions.",
    version="0.1.0",
    docs_url="/docs",
    redoc_url="/redoc",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ---------------------------------------------------------------------------
# API key auth (simple header check — replace with OAuth2 for production)
# ---------------------------------------------------------------------------

@app.middleware("http")
async def auth_middleware(request: Request, call_next):
    # Skip auth on health check and docs
    if request.url.path in ("/health", "/docs", "/redoc", "/openapi.json"):
        return await call_next(request)
    key = request.headers.get("X-API-Key", "")
    if key != API_KEY:
        return JSONResponse(status_code=401, content={"detail": "Invalid or missing API key"})
    return await call_next(request)


# ---------------------------------------------------------------------------
# Latency logging middleware
# ---------------------------------------------------------------------------

@app.middleware("http")
async def timing_middleware(request: Request, call_next):
    t0 = time.monotonic()
    response = await call_next(request)
    elapsed_ms = int((time.monotonic() - t0) * 1000)
    response.headers["X-Suraksha-Latency-Ms"] = str(elapsed_ms)
    return response


# ---------------------------------------------------------------------------
# DB init on startup
# ---------------------------------------------------------------------------

@app.on_event("startup")
async def on_startup():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    logger.info("Suraksha control plane started — DB tables ensured.")


# ---------------------------------------------------------------------------
# Routers
# ---------------------------------------------------------------------------

app.include_router(evaluate.router, prefix="/api/v1", tags=["evaluate"])
app.include_router(audit.router, prefix="/api/v1", tags=["audit"])
app.include_router(policies.router, prefix="/api/v1", tags=["policies"])

# Approval callback router (email)
app.include_router(approval_router.router)


@app.get("/health", tags=["health"])
async def health() -> dict:
    return {"status": "ok", "service": "suraksha-control-plane"}
