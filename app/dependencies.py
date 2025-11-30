import logging
import os
from logging import LogRecord
from typing import AsyncGenerator, Annotated

from fastapi import Depends
from redis import asyncio as aioredis
from redis.asyncio import Redis
from slowapi import Limiter
from slowapi.util import get_remote_address
from starlette.requests import Request

BRANCH_NAME = os.getenv("BRANCH_NAME", "main")

project_base = os.getenv("PROJECT_NAME", "TasteMate")

if BRANCH_NAME == "main":
    PROJECT_NAME = project_base
else:
    PROJECT_NAME = f"{project_base} ({BRANCH_NAME})"
API_KEY = os.getenv("API_KEY", "TEST")
FRONTEND_URL = os.getenv("FRONTEND_URL", "http://localhost")  # for CORS rule
DATABASE_URL = os.getenv("DATABASE_URL", "postgresql+psycopg2://postgres:password@localhost:5432/tastemate")
REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379")
REDIS_PASSWORD = os.getenv("REDIS_PASSWORD", "password")
DEBUG = os.getenv("DEBUG", "false").lower() == "true"
BASE_URL = os.getenv("BASE_URL", "http://localhost")
LIMITER_ENABLED = os.getenv("LIMITER_ENABLED", "true").lower() == "true"
ALLOWED_EXTENSIONS = {"jpg", "jpeg", "png", "webp"}
UPLOAD_DIR = "recipe/pictures"


# config number helper
def env_int(name: str, default: int) -> int:
    value = os.getenv(name, str(default))
    try:
        return int(value)
    except ValueError:
        print(f"WARNING: Env variable {name}='{value}' is not a valid int. Using default={default}")
        return default


# config options
SET_LINK_LIFETIME_MINUTES = env_int("SET_LINK_LIFETIME_MINUTES", 10)
RESET_LINK_LIFETIME_MINUTES = env_int("RESET_LINK_LIFETIME_MINUTES", 10)
ACCESS_TOKEN_EXPIRE_MINUTES = env_int("ACCESS_TOKEN_EXPIRE_MINUTES", (1 * 60))  # 1 hour
REFRESH_TOKEN_EXPIRE_MINUTES = env_int("REFRESH_TOKEN_EXPIRE_MINUTES", (24 * 60) * 90)  # 90 days
MAX_IMAGE_SIZE = env_int("MAX_IMAGE_SIZE", 10) * 1024 * 1024
MAX_IMAGES_PER_RECIPE = env_int("MAX_IMAGES_PER_RECIPE", 10)
SIGNUP_CODE_DIGITS = env_int("SIGNUP_CODE_DIGITS", 6)

limiter = Limiter(key_func=get_remote_address, enabled=LIMITER_ENABLED)


async def get_redis(request: Request) -> AsyncGenerator[aioredis.Redis, None]:
    redis = request.app.state.redis
    if not redis:
        raise RuntimeError("Redis client not initialized")
    yield redis


RedisDep = Annotated[Redis, Depends(get_redis)]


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
