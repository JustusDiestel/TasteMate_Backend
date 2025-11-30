import json
import uuid
from datetime import timedelta
from typing import Annotated

from fastapi import Form
from pydantic import BaseModel, StringConstraints
from sqlmodel import select
from starlette import status
from starlette.exceptions import HTTPException
from starlette.requests import Request
from werkzeug.security import generate_password_hash

from app.database.models import SessionDep, BannedEmail
from app.dependencies import PROJECT_NAME, SIGNUP_CODE_DIGITS, limiter, RedisDep, SET_LINK_LIFETIME_MINUTES
from app.helpers.auth_helpers import is_valid_username, is_email, get_user_by_email, get_user_by_name
from app.helpers.general_helpers import send_email, random_ndigit_int
from . import router


class SignupFormData(BaseModel):
    email: Annotated[str, StringConstraints(max_length=255)]
    username: Annotated[str, StringConstraints(max_length=255)]
    password: Annotated[str, StringConstraints(max_length=255)]


class SignupTokenResponse(BaseModel):
    token: Annotated[str, StringConstraints(max_length=255)]


@router.post(
    "/signup",
    tags=["auth"],
    summary=f"Sign up for {PROJECT_NAME}",
    response_model=SignupTokenResponse,
    description="Signup with email and if it's not yet present, you'll receive a code via email, "
                "which you can use to sign up using the confirm_signup route",
    responses={
        status.HTTP_403_FORBIDDEN: {
            "description": "Email is blocked",
        },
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
) -> SignupTokenResponse:
    if not is_valid_username(form.username):
        raise HTTPException(status_code=422, detail="Username darf nur buchstaben, Zahlen und - und _ haben")
    if not is_email(form.email):
        raise HTTPException(status_code=422, detail="Ungültige E-Mail")
    if session.scalar(select(BannedEmail).where(BannedEmail.email == form.email)):
        raise HTTPException(status_code=403, detail="Diese E-Mail ist gesperrt.")

    if get_user_by_email(form.email, session):
        raise HTTPException(status_code=409, detail="Email wird bereits genutzt")

    if get_user_by_name(form.username, session):
        raise HTTPException(status_code=409, detail="Username bereits vergeben")

    # User does not exist, so we can send the confirmation mail
    token = uuid.uuid4()
    code_to_send = random_ndigit_int(SIGNUP_CODE_DIGITS)
    data = {
        "email": form.email,
        "name": form.username,
        "password": generate_password_hash(form.password, method="scrypt"),
        "code": code_to_send,
    }

    await redis_client.setex(f"new_user:{token}", timedelta(minutes=SET_LINK_LIFETIME_MINUTES), json.dumps(data))

    try:
        await send_email(
            "newUser.txt",
            form.email,
            f"Nur ein Schritt zu {PROJECT_NAME}",
            PROJECT_NAME,
            {"PERSON_NAME": form.username, "TIMER": SET_LINK_LIFETIME_MINUTES, "CODE": code_to_send},
        )
    except Exception as err:
        await redis_client.delete(f"new_user:{token}")
        raise HTTPException(status_code=500, detail=f"Fehler beim senden der mail: {str(err)}")

    return SignupTokenResponse(token=str(token))
