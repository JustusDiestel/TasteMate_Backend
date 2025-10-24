from contextlib import asynccontextmanager
from typing import Any, AsyncGenerator

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.openapi.utils import get_openapi

from app.dependencies import PROJECT_NAME, FRONTEND_URL, get_logger


def custom_openapi() -> dict[str, Any]:
    description = f"""
    {PROJECT_NAME} helps you do awesome stuff. 🚀
    """

    if app.openapi_schema:
        return app.openapi_schema

    openapi_schema = get_openapi(
        title=PROJECT_NAME,
        description=description,
        summary="Simple Music Tracking App",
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

    # Run app
    yield
    # Teardown


# INIT APP
app = FastAPI(openapi_tags=[], lifespan=lifespan)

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
