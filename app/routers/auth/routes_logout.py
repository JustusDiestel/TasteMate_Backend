import json
from typing import Annotated

from fastapi import Header
from starlette import status
from starlette.exceptions import HTTPException

from . import router
from ...dependencies import PROJECT_NAME, RedisDep
from ...helpers.auth_helpers import revoke_redis_session
from ...helpers.general_helpers import SimpleMessage


@router.delete(
    "/logout",
    tags=["auth"],
    summary=f"Log user out of {PROJECT_NAME}",
    response_model=SimpleMessage,
    description="Log out of the application. Deletes all login tokens from this session",
    responses={
        status.HTTP_401_UNAUTHORIZED: {
            "description": "Invalid refresh token",
        },
    },
)
async def do_logout(
    refresh_token: Annotated[str, Header(max_length=250)],
    redis_client: RedisDep,
) -> SimpleMessage:
    session_data = await redis_client.get(f"session:refresh:{refresh_token}")
    if not session_data:
        raise HTTPException(status_code=401, detail="Invalid refresh token - token not found")

    session_data = json.loads(session_data)
    access_token = session_data["access_token"]
    await revoke_redis_session(refresh_token, access_token, redis_client)

    return SimpleMessage(message="Erfolgreich abgemeldet")
