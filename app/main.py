import os
from contextlib import asynccontextmanager
from typing import Any, AsyncGenerator

import redis.asyncio as aioredis
from alembic import command
from alembic.config import Config
from fastapi import FastAPI, Header, HTTPException, Depends
from fastapi.middleware.cors import CORSMiddleware
from fastapi.openapi.utils import get_openapi
from starlette import status
from starlette.responses import RedirectResponse

from app.database.models import create_all_tables
from app.dependencies import PROJECT_NAME, FRONTEND_URL, get_logger, REDIS_PASSWORD, REDIS_URL, API_KEY
from app.routers.admin import router as admin_router
from app.routers.auth import router as auth_router
from app.routers.auth.password import router as password_router
from app.routers.recipe import router as recipe_router
from app.routers.recipe.preferences import router as recipe_preferences_router
from app.routers.recipe.preferences.history import router as history_router
from app.routers.recipe.search import router as recipe_search_router
from app.routers.user import router as user_router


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
    openapi_schema["tags"] = [
        {
            "name": "auth",
            "description": "🔐 Authentication",
        },
        {
            "name": "password",
            "description": "🔑 Password",
        },
        {
            "name": "user",
            "description": "🙎‍♂️🙎‍♀️ User Information",
        },
        {
            "name": "recipe",
            "description": "🥘‍ Recipes",
        },
        {
            "name": "preferences",
            "description": "❤️‍ Recipe Preferences",
        },
        {
            "name": "history",
            "description": "🕖 Like/Dislike History",
        },
        {
            "name": "search",
            "description": "🔎 Search",
        },
        {
            "name": "admin",
            "description": "👨‍💻 Admin",
        },
    ]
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


# require api key
def verify_api_key(x_api_key: str = Header(...)) -> None:
    if x_api_key != API_KEY:
        raise HTTPException(status_code=401, detail="Invalid API key")


# INIT APP
app = FastAPI(lifespan=lifespan, dependencies=[Depends(verify_api_key)])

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
app.include_router(recipe_preferences_router)
app.include_router(recipe_router)
app.include_router(recipe_search_router)
app.include_router(auth_router)
app.include_router(password_router)
app.include_router(user_router)
app.include_router(history_router)
app.include_router(admin_router)


@app.get(
    "/",
    summary="The Api Docs",
    tags=["other"],
    dependencies=[],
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
