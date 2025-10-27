import json
from typing import Annotated

from fastapi import Header
from sqlmodel import select
from starlette import status
from starlette.exceptions import HTTPException
from starlette.requests import Request

from . import router
from ...database.models import SessionDep, UserDB
from ...dependencies import RedisDep
from ...helpers.auth_helpers import Token, store_redis_session, revoke_redis_session


@router.put(
    "/refresh",
    tags=["auth"],
    summary="Refresh Token for user",
    description="Refresh the access token for a user. "
                "The old tokens will become **immediately** invalid and can no longer be used",
    responses={
        status.HTTP_401_UNAUTHORIZED: {
            "description": "Invalid credentials",
            "content": {"application/json": {"example": {"detail": "Invalid credentials"}}},
        }
    },
)
async def update_token(
        refresh_token: Annotated[str, Header(max_length=2500)],
        request: Request,
        db_session: SessionDep,
        redis_client: RedisDep,
) -> Token:
    # Validate the refresh token
    session = await redis_client.get(f"session:refresh:{refresh_token}")

    if not session:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid refresh token!")

    session = json.loads(session)

    statement = select(UserDB).where(UserDB.user_id == session["user_id"])
    user = db_session.exec(statement).first()

    # Store new session
    token = await store_redis_session(user, redis_client)

    # Revoke the old session
    await revoke_redis_session(refresh_token, session["access_token"], redis_client)

    return token
