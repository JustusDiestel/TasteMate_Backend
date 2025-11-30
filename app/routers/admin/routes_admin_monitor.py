import inspect
from typing import Optional

import psutil
from pydantic import BaseModel
from sqlmodel import text
from starlette import status
from starlette.requests import Request

from . import router
from ...database.models import SessionDep
from ...dependencies import limiter, RedisDep
from ...helpers.auth_helpers import admin_dep


# --- Response Models ---


class CPUStatus(BaseModel):
    usage_percent: float


class MemoryStatus(BaseModel):
    total_mb: float
    used_mb: float
    percent: float


class ServiceStatus(BaseModel):
    status: str  # "online" | "offline"
    details: Optional[str] = None


class MonitorResponse(BaseModel):
    cpu: CPUStatus
    memory: MemoryStatus
    redis: ServiceStatus
    database: ServiceStatus


# --- Endpoint ---


@router.get(
    "/monitor",
    tags=["admin"],
    summary="Get system and service status",
    description="Returns current CPU, memory, Redis, and database status.",
    response_model=MonitorResponse,
    responses={
        status.HTTP_403_FORBIDDEN: {
            "description": "You do not have permission to access this resource",
        },
    },
)
@limiter.limit("30/minute")
async def monitor_system(
        request: Request,
        session: SessionDep,
        redis_client: RedisDep,
        admin_user: admin_dep,
) -> MonitorResponse:
    # CPU + Memory
    cpu_usage = psutil.cpu_percent(interval=0.5)
    mem = psutil.virtual_memory()

    redis_error: str | None = None
    db_error: str | None = None

    # Redis check
    try:
        ping_result = redis_client.ping()
        if inspect.isawaitable(ping_result):
            redis_status = await ping_result
        else:
            redis_status = ping_result
    except Exception as e:
        redis_status = False
        redis_error = str(e)
    else:
        redis_error = None

    # DB check
    try:
        with session.connection() as conn:
            conn.execute(text("SELECT 1"))
        db_status = True
        db_error = None
    except Exception as e:
        db_status = False
        db_error = str(e)

    return MonitorResponse(
        cpu=CPUStatus(usage_percent=cpu_usage),
        memory=MemoryStatus(
            total_mb=round(mem.total / (1024 * 1024), 2),
            used_mb=round(mem.used / (1024 * 1024), 2),
            percent=mem.percent,
        ),
        redis=ServiceStatus(
            status="online" if redis_status else "offline",
            details=redis_error,
        ),
        database=ServiceStatus(
            status="online" if db_status else "offline",
            details=db_error,
        ),
    )
