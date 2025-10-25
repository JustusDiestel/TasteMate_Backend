import json
import uuid
from datetime import timedelta
from typing import Annotated  # erlaubt zusätzliche Regeln an zu hängen - string + minlänge + maxlänge etc.

from fastapi import APIRouter, Form
from pydantic import BaseModel, StringConstraints  # Daten typisieren - wandelt eingaben automatisch für uns um
from sqlalchemy.exc import SQLAlchemyError
from starlette import status
from starlette.exceptions import HTTPException
from starlette.requests import Request
from werkzeug.security import generate_password_hash

from ...database.models import SessionDep, UserDB, UserRole
from ...dependencies import PROJECT_NAME, limiter, RESET_LINK_LIFETIME_MINUTES, RedisDep, FRONTEND_URL, get_logger
from ...helpers.auth_helpers import is_email, get_user_by_email, is_existing_email, get_user_by_name
from ...helpers.general_helpers import SimpleMessage, send_email

router = APIRouter(prefix="/auth/password")

"""
Pydantic Model, dass mir beschreibt welche Daten ich beim Signup brauche -
FastApi nutzt das dann um eingaben zu validieren
"""


class PasswordCreateFormData(BaseModel):
    password: Annotated[str, StringConstraints(max_length=255)]
    token: Annotated[str, StringConstraints(max_length=255)]


class RequestResetPasswordFormular(BaseModel):
    email: Annotated[str, StringConstraints(max_length=255)]
    redirect_path: Annotated[str, StringConstraints(max_length=255)]


class ChangePasswordFormular(BaseModel):
    email: Annotated[str, StringConstraints(max_length=255)]
    new_password: Annotated[str, StringConstraints(max_length=255)]
    repeat_new_password: Annotated[str, StringConstraints(max_length=255)]
    token: Annotated[str, StringConstraints(max_length=255)]


@router.post(
    "/create",
    tags=["auth"],
    summary="Set Password",
    description="Sets password after it was requested. Requires the token from the email",
    responses={
        status.HTTP_404_NOT_FOUND: {
            "description": "Token not Found",
        },
        status.HTTP_409_CONFLICT: {
            "description": "Email/Username already in use",
        },
    },
)
@limiter.limit("1/minute")
async def request_set_password(
        form: Annotated[PasswordCreateFormData, Form()], request: Request, session: SessionDep, redis_client: RedisDep
) -> SimpleMessage:
    reset_request = await redis_client.get(f"password_set:{form.token}")

    if not reset_request:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Token not found")

    data = json.loads(reset_request)
    email = data["email"]
    name = data["name"]

    if get_user_by_email(email, session):
        raise HTTPException(status_code=409, detail="Email wird schon verwendet")

    if get_user_by_name(name, session):
        raise HTTPException(status_code=409, detail="Username bereits vergeben")

    try:
        password = generate_password_hash(form.password, method="scrypt")
        user = UserDB(email=email, name=name, password=password, role=UserRole.USER)
        session.add(user)
        session.commit()
    except SQLAlchemyError as err:
        get_logger().error(f"SQLAlchemyError whilst trying to insert new User: {str(err)}")
        session.rollback()
        raise HTTPException(status_code=500, detail=f"SQLAlchemyError beim Eintragen des neuen User: {str(err)}")

    await redis_client.delete(f"password_set:{form.token}")

    return SimpleMessage(message="Password wurde erfolgreich gesetzt.")


@router.post(
    "/forgot",
    tags=["password"],
    summary="Request a password change; Handles resetting the password.",
    response_model=SimpleMessage,
    description=(
            f"Request a password password by entering your email. "
            f"The password link is sent via email and will redirect to {FRONTEND_URL}<redirect_path><token> "
        f"where the user can set a new password."
    ),
    responses={
        status.HTTP_422_UNPROCESSABLE_CONTENT: {
            "description": "Email/Name incorrectly formatted",
        },
    },
)
@limiter.limit("1/min")
async def req_password_reset(
    form: Annotated[RequestResetPasswordFormular, Form()], request: Request, session: SessionDep, redis_client: RedisDep
) -> SimpleMessage:
    if not is_email(form.email):
        raise HTTPException(status_code=422, detail="Ungültige E-Mail")

    if not is_existing_email(form.email, session):
        raise HTTPException(status_code=404, detail="E-Mail existiert nicht")

    token = uuid.uuid4()
    data = {
        "email": form.email,
    }

    await redis_client.setex(
        f"password_reset:{token}", timedelta(minutes=RESET_LINK_LIFETIME_MINUTES), json.dumps(data)
    )
    link_to_reset = f"{FRONTEND_URL}{token}"

    try:
        await send_email(
            "passwordReset.txt",
            form.email,
            f"Passwort zurücksetzten für dein {PROJECT_NAME} Account",
            PROJECT_NAME,
            {"TIMER": RESET_LINK_LIFETIME_MINUTES, "LINK": link_to_reset,
             "PERSON_NAME": get_user_by_email(form.email, session)},
        )
    except Exception as err:
        await redis_client.delete(f"password_reset:{token}")
        raise HTTPException(status_code=500, detail=f"Fehler beim senden der mail: {str(err)}")

    return SimpleMessage(message="E-Mail wurde versendet. Bitte überprüfe dein Postfach.")


@router.post(
    "/reset",
    tags=["password"],
    summary="Reset Password",
    description="Resets password if requested. Requires the token from the email",
    responses={
        status.HTTP_404_NOT_FOUND: {
            "description": "Token not Found",
        },
    },
)
@limiter.limit("5/minute")
async def request_reset_password(
    form: Annotated[ChangePasswordFormular, Form()], request: Request, session: SessionDep, redis_client: RedisDep
) -> SimpleMessage:
    reset_request = await redis_client.get(f"password_reset:{form.token}")

    if not reset_request:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Token not found")

    data = json.loads(reset_request)
    email = data["email"]

    if not is_existing_email(email, session):
        raise HTTPException(status_code=404, detail="Email nicht in der Datenbank gefunden!")

    try:
        password = generate_password_hash(form.new_password, method="scrypt")
        user = get_user_by_email(email, session)

        if user is None:
            raise HTTPException(status_code=404, detail="Benutzer nicht gefunden")

        user.password = password
        session.commit()
    except SQLAlchemyError as err:
        get_logger().error(f"SQLAlchemyError whilst trying to password the password: {str(err)}")
        session.rollback()
        raise HTTPException(status_code=500, detail=f"SQLAlchemyError beim Eintragen des neuen Passworts: {str(err)}")

    await redis_client.delete(f"password_reset:{form.token}")

    return SimpleMessage(message="Password wurde erfolgreich neu gesetzt.")
