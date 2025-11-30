from typing import Annotated

from fastapi import Depends
from fastapi.security import OAuth2PasswordRequestForm
from sqlmodel import select
from starlette import status
from starlette.exceptions import HTTPException
from starlette.requests import Request
from werkzeug.security import check_password_hash

from . import router
from ...database.models import SessionDep, BannedEmail
from ...dependencies import ACCESS_TOKEN_EXPIRE_MINUTES, REFRESH_TOKEN_EXPIRE_MINUTES, limiter, RedisDep
from ...helpers.auth_helpers import Token, get_user_by_name, store_redis_session, get_user_by_email


@router.post(
    "/login",
    tags=["auth"],
    summary="Login for Access Token",
    description=f"Login with email and password to get an access token "
    f"(expires after {round(ACCESS_TOKEN_EXPIRE_MINUTES / 60 / 24)} days) "
    f"and a refresh token (expires after {round(REFRESH_TOKEN_EXPIRE_MINUTES / 60 / 24)} days)",
    responses={
        status.HTTP_401_UNAUTHORIZED: {
            "description": "Invalid Login",
        },
    },
)
@limiter.limit("3/minute")
async def login_for_access_token(
    form_data: Annotated[OAuth2PasswordRequestForm, Depends()],
    request: Request,
    session: SessionDep,
    redis_client: RedisDep,
) -> Token:
    # Authenticate user
    user = get_user_by_name(form_data.username, session)
    if not user:
        user = get_user_by_email(form_data.username, session)
    if not user or not check_password_hash(user.password, form_data.password):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Incorrect username or password")

    banned_emails = session.exec(select(BannedEmail.email)).all()

    if user.email in banned_emails:
        raise HTTPException(
            status_code=403,
            detail="Diese E-Mail ist gesperrt und kann sich nicht registrieren.",
        )

    # Store session in Redis
    return await store_redis_session(user, redis_client)
