import os
from contextlib import asynccontextmanager
from typing import Any, AsyncGenerator

import redis.asyncio as aioredis
from alembic import command
from alembic.config import Config
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.openapi.utils import get_openapi
from starlette import status
from starlette.responses import RedirectResponse

from app.database.models import create_all_tables
from app.dependencies import PROJECT_NAME, FRONTEND_URL, get_logger, REDIS_PASSWORD, REDIS_URL, DATABASE_URL
from app.routers.auth.auth import router as registration_router
from app.routers.password.password import router as password_reset_router


def run_alembic_upgrade() -> None:
    alembic_cfg = Config(os.path.join(os.path.dirname(__file__), "..", "alembic.ini"))
    command.upgrade(alembic_cfg, "head")


def custom_openapi() -> dict[str, Any]:
    description = f"""
    {PROJECT_NAME} helps you do awesome stuff.
    """

    if app.openapi_schema:
        return app.openapi_schema

    openapi_schema = get_openapi(
        title=PROJECT_NAME,
        description=description,
        summary="Simple Rezept Matching App",
        version="0.0.1",
        openapi_version="3.1.0",
        routes=app.routes,
    )
    openapi_schema["info"]["x-logo"] = {"url": "https://fastapi.tiangolo.com/img/logo-margin/logo-teal.png"}
    app.openapi_schema = openapi_schema
    return app.openapi_schema


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, Any]:
    lifespan_logger = get_logger("lifespan")

    # Setup
    lifespan_logger.info("Started lifespan")

    # ── Startup ─────────────────────────
    create_all_tables()
    lifespan_logger.info("Created all tables")
    app.state.redis = aioredis.from_url(
        REDIS_URL,
        db=0,
        decode_responses=True,
        password=REDIS_PASSWORD,
    )
    lifespan_logger.info("Redis connected")

    yield  # App runs here
    # ── Shutdown ────────────────────────

    if app.state.redis:
        await app.state.redis.aclose()
        lifespan_logger.info("Redis connection closed")


# INIT APP
open_api_tags = [
    {
        "name": "auth",
        "description": "🔐 Authentication",
    },
    {
        "name": "user",
        "description": "🙎‍♂️🙎‍♀️ User Information",
    },
    {
        "name": "password",
        "description": "Passwort zuruecksetzen",
    },
]
app = FastAPI(openapi_tags=open_api_tags, lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost",
        "http://127.0.0.1",
        FRONTEND_URL,  # frontend url
    ],
    allow_credentials=True,
    allow_methods=["*"],  # <- allow all methods (GET, POST, etc.)
    allow_headers=["*"],  # <- allow all headers
)

app.openapi = custom_openapi  # type: ignore[method-assign]


# routers
app.include_router(registration_router)
app.include_router(password_reset_router)


print(DATABASE_URL)


@app.get(
    "/",
    summary="The Api Docs",
    tags=["other"],
    description="This directly links to this api documentation",
    responses={
        status.HTTP_303_SEE_OTHER: {
            "description": "Redirect to docs",
            "content": {"application/json": {"example": {"detail": "Redirecting to docs"}}},
        },
    },
    status_code=status.HTTP_303_SEE_OTHER,
)
async def root() -> RedirectResponse:
    return RedirectResponse("/docs", status_code=status.HTTP_303_SEE_OTHER)
