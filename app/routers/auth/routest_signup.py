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

from app.database.models import SessionDep, BannedEmail
from app.dependencies import PROJECT_NAME, FRONTEND_URL, limiter, RedisDep, SET_LINK_LIFETIME_MINUTES
from app.helpers.auth_helpers import is_valid_username, is_email, get_user_by_email, get_user_by_name
from app.helpers.general_helpers import SimpleMessage, send_email
from . import router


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
    f"<redirect_path><token>. "
    f"The redirect path should be the path of the frontend that handles setting the password",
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
    if session.scalar(select(BannedEmail).where(BannedEmail.email == form.email)):
        raise HTTPException(status_code=403, detail="Diese E-Mail ist gesperrt.")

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
        await redis_client.delete(f"password_set:{token}")
        raise HTTPException(status_code=500, detail=f"Fehler beim senden der mail: {str(err)}")

    return SimpleMessage(message="E-Mail wurde versendet. Bitte überprüfe dein Postfach.")
