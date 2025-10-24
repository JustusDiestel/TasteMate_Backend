import logging
import os
from logging import LogRecord
from typing import AsyncGenerator
from redis import asyncio as aioredis
from starlette.requests import Request

PROJECT_NAME = "TasteMate"
FRONTEND_URL = os.getenv("FRONTEND_URL", "http://localhost")  # for CORS rule
DATABASE_URL = os.getenv("DATABASE_URL", "postgresql+psycopg2://postgres:password@localhost:5432/tastemate")
REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379")
REDIS_PASSWORD = os.getenv("REDIS_PASSWORD", "password")
DEBUG = os.getenv("DEBUG", "false").lower() == "true"


async def get_redis(request: Request) -> AsyncGenerator[aioredis.Redis, None]:
    redis = request.app.state.redis
    if not redis:
        raise RuntimeError("Redis client not initialized")
    yield redis


def get_logger(name: str | None = None) -> logging.Logger:
    if not name:
        name = PROJECT_NAME
    else:
        name = name.upper()

    # ANSI color codes
    RESET = "\x1b[0m"
    COLORS = {
        "DEBUG": "\x1b[36m",  # cyan
        "INFO": "\x1b[32m",  # green
        "WARNING": "\x1b[33m",  # yellow
        "ERROR": "\x1b[31m",  # red
        "CRITICAL": "\x1b[35m",  # magenta
    }

    class ColoredFormatter(logging.Formatter):
        def format(self, record: LogRecord) -> str:
            color = COLORS.get(record.levelname, RESET)
            record.levelname = (
                f"{color}{record.levelname}{RESET} [{color}{name}{RESET}]"
                if name != PROJECT_NAME
                else f"{color}{record.levelname}{RESET}"
            )
            return super().format(record)

    # Setup logger
    logger = logging.getLogger(name)
    logger.propagate = False
    logger.setLevel(logging.DEBUG if DEBUG else logging.INFO)

    handler = logging.StreamHandler()
    formatter = ColoredFormatter("%(levelname)s:     %(message)s", datefmt="%Y-%m-%d %H:%M:%S")
    handler.setFormatter(formatter)
    logger.addHandler(handler)

    return logger
