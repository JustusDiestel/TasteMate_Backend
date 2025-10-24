import json
import uuid
from datetime import timedelta
from typing import Annotated

from fastapi import APIRouter, Form
from pydantic import BaseModel, StringConstraints
from sqlalchemy.exc import SQLAlchemyError
from starlette import status
from starlette.exceptions import HTTPException
from starlette.requests import Request
from werkzeug.security import generate_password_hash

from ...database.models import SessionDep, UserDB, UserRole
from ...dependencies import PROJECT_NAME, limiter, RESET_LINK_LIFETIME_MINUTES, RedisDep, FRONTEND_URL, get_logger
from ...helpers.auth_helpers import is_email, get_user_by_email, get_user_by_name, is_valid_username
from ...helpers.general_helpers import SimpleMessage, send_email

router = APIRouter(prefix="/auth")


class SignupFormData(BaseModel):
    email: Annotated[str, StringConstraints(max_length=255)]
    name: Annotated[str, StringConstraints(max_length=255)]
    redirect_path: Annotated[str, StringConstraints(max_length=255)]


class PasswordCreateFormData(BaseModel):
    password: Annotated[str, StringConstraints(max_length=255)]
    token: Annotated[str, StringConstraints(max_length=255)]


@router.post(
    "/signup",
    tags=["auth"],
    summary=f"Sign up for {PROJECT_NAME}",
    response_model=SimpleMessage,
    description=f"Signup with email and if it's not yet present, you'll receive an email confirmation link, "
                f"where you can then set your password. The redirect url is built as follows {FRONTEND_URL}"
                f"<redirect_path><token>. The redirect path should be the path of the frontend that handles resetting",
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

    await redis_client.setex(
        f"password_reset:{token}", timedelta(minutes=RESET_LINK_LIFETIME_MINUTES), json.dumps(data)
    )
    link_to_reset = f"{FRONTEND_URL}{form.redirect_path}{token}?name={form.name}"

    try:
        await send_email(
            "newUser.txt",
            form.email,
            f"Nur ein Schritt zu {PROJECT_NAME}",
            PROJECT_NAME,
            {"PERSON_NAME": form.name, "TIMER": RESET_LINK_LIFETIME_MINUTES, "LINK": link_to_reset},
        )
    except Exception as err:
        await redis_client.delete(f"password_reset:{token}")
        raise HTTPException(status_code=500, detail=f"Fehler beim senden der mail: {str(err)}")

    return SimpleMessage(message="E-Mail wurde versendet. Bitte überprüfe dein Postfach.")


@router.post(
    "/password/create",
    tags=["auth"],
    summary="Reset Password",
    description="Resets password after it was requested. Requires the token from the email",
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
async def request_reset_password(
        form: Annotated[PasswordCreateFormData, Form()], request: Request, session: SessionDep, redis_client: RedisDep
) -> SimpleMessage:
    reset_request = await redis_client.get(f"password_reset:{form.token}")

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

    await redis_client.delete(f"password_reset:{form.token}")

    return SimpleMessage(message="Password wurde erfolgreich gesetzt.")
