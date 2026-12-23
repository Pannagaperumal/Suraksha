"""FastAPI control plane: application entrypoint."""

from __future__ import annotations

import hmac
import logging
import time
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from .. import __version__
from .db import schema  # noqa: F401  registers the tables
from .db.database import Base, engine
from .keys import agent_key, approver_key, check_keys
from .routers import approval, audit, evaluate, policies
from .services.policies import load_policies

logging.basicConfig(level=logging.INFO, format="%(asctime)s  %(levelname)-8s  %(name)s  %(message)s")
logger = logging.getLogger("suraksha.api")

# The approval page has no key: its link carries a signed token instead.
PUBLIC_PATHS = {"/health", "/docs", "/redoc", "/openapi.json", "/approval/confirm"}


@asynccontextmanager
async def lifespan(_app: FastAPI):
    check_keys()
    load_policies()
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    logger.info("Suraksha control plane started")
    yield
    await engine.dispose()


app = FastAPI(
    title="Suraksha Control Plane",
    description="Decides whether an AI agent's action is allowed, blocked or needs a person.",
    version=__version__,
    lifespan=lifespan,
)


@app.middleware("http")
async def authenticate(request: Request, call_next):
    start = time.perf_counter()
    path = request.url.path
    if path not in PUBLIC_PATHS:
        # Agents hold the agent key. It must not let them approve an action or read what others did.
        for_people = path.endswith("/decide") or path == "/api/v1/audit"
        expected = approver_key() if for_people else agent_key()
        given = request.headers.get("X-API-Key", "")
        if not hmac.compare_digest(given.encode(), expected.encode()):
            return JSONResponse(status_code=401, content={"detail": "Invalid or missing API key"})
    response = await call_next(request)
    response.headers["X-Suraksha-Latency-Ms"] = f"{(time.perf_counter() - start) * 1000:.1f}"
    return response


app.include_router(evaluate.router, prefix="/api/v1", tags=["evaluate"])
app.include_router(approval.router, tags=["approval"])
app.include_router(audit.router, prefix="/api/v1", tags=["audit"])
app.include_router(policies.router, prefix="/api/v1", tags=["policies"])


@app.get("/health", tags=["health"])
async def health() -> dict:
    return {"status": "ok", "service": "suraksha-control-plane"}
