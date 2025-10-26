import json
import uuid
from datetime import timedelta
from typing import Annotated

from fastapi import APIRouter, Form, Depends, Header
from fastapi.security import OAuth2PasswordRequestForm
from pydantic import BaseModel, StringConstraints
from sqlmodel import select
from starlette import status
from starlette.exceptions import HTTPException
from starlette.requests import Request
from werkzeug.security import check_password_hash

from ...database.models import SessionDep, UserDB
from ...dependencies import (
    PROJECT_NAME,
    limiter,
    RedisDep,
    FRONTEND_URL, ACCESS_TOKEN_EXPIRE_MINUTES, REFRESH_TOKEN_EXPIRE_MINUTES,
)
from ...dependencies import SET_LINK_LIFETIME_MINUTES
from ...helpers.auth_helpers import (
    is_email,
    get_user_by_email,
    get_user_by_name,
    is_valid_username, Token, store_redis_session, revoke_redis_session, user_dep, UserData,
)
from ...helpers.general_helpers import SimpleMessage, send_email

router = APIRouter(prefix="/auth")


class SignupFormData(BaseModel):
    email: Annotated[str, StringConstraints(max_length=255)]
    name: Annotated[str, StringConstraints(max_length=255)]
    redirect_path: Annotated[str, StringConstraints(max_length=255)]


@router.post(
    "/signup",
    tags=["auth"],
    summary=f"Sign up for {PROJECT_NAME}",
    response_model=SimpleMessage,
    description=f"Signup with email and if it's not yet present, you'll receive an email confirmation link, "
    f"where you can then set your password. The redirect url is built as follows {FRONTEND_URL}"
    f"<redirect_path><token>. The redirect path should be the path of the frontend that handles setting the password",
    responses={
        status.HTTP_409_CONFLICT: {
            "description": "Email/Name already in use",
        },
        status.HTTP_422_UNPROCESSABLE_CONTENT: {
            "description": "Email/Name incorrectly formatted",
        },
    },
)
@limiter.limit("10/hour")
async def signup(
    form: Annotated[SignupFormData, Form()], request: Request, session: SessionDep, redis_client: RedisDep
) -> SimpleMessage:
    if not is_valid_username(form.name):
        raise HTTPException(status_code=422, detail="Username darf nur buchstaben, Zahlen und - und _ haben")
    if not is_email(form.email):
        raise HTTPException(status_code=422, detail="Ungültige E-Mail")

    if get_user_by_email(form.email, session):
        raise HTTPException(status_code=409, detail="Email wird bereits genutzt")

    if get_user_by_name(form.name, session):
        raise HTTPException(status_code=409, detail="Username bereits vergeben")

    # User does not exist, so we can send the confirmation mail
    token = uuid.uuid4()
    data = {
        "email": form.email,
        "name": form.name,
    }

    await redis_client.setex(f"password_set:{token}", timedelta(minutes=SET_LINK_LIFETIME_MINUTES), json.dumps(data))
    link_to_set = f"{FRONTEND_URL}{form.redirect_path}{token}?name={form.name}"

    try:
        await send_email(
            "newUser.txt",
            form.email,
            f"Nur ein Schritt zu {PROJECT_NAME}",
            PROJECT_NAME,
            {"PERSON_NAME": form.name, "TIMER": SET_LINK_LIFETIME_MINUTES, "LINK": link_to_set},
        )
    except Exception as err:
        await redis_client.delete(f"password_reset:{token}")
        raise HTTPException(status_code=500, detail=f"Fehler beim senden der mail: {str(err)}")

    return SimpleMessage(message="E-Mail wurde versendet. Bitte überprüfe dein Postfach.")


@router.post(
    "/login",
    tags=["auth"],
    summary="Login for Access Token",
    description=f"Login with email and password to get an access token "
                f"(expires after {round(ACCESS_TOKEN_EXPIRE_MINUTES / 60 / 24)} days) "
                f"and a refresh token (expires after {round(REFRESH_TOKEN_EXPIRE_MINUTES / 60 / 24)} days)",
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
    if not user or not check_password_hash(user.password, form_data.password):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Incorrect username or password")

    # Store session in Redis
    return await store_redis_session(user, redis_client)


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


@router.get(
    "/user",
    tags=["user"],
    summary="Get Users data",
    description="Get the users name, id and their access rights",
    responses={
        status.HTTP_401_UNAUTHORIZED: {
            "description": "Invalid credentials",
            "content": {"application/json": {"example": {"detail": "Invalid credentials"}}},
        }
    },
)
@limiter.limit("5/minute")
async def read_user_data(user: user_dep, request: Request) -> UserData:
    return user
