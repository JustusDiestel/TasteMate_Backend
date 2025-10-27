import json
import uuid
from datetime import timedelta
from typing import Annotated

from fastapi import Form
from pydantic import BaseModel, StringConstraints
from starlette import status
from starlette.exceptions import HTTPException
from starlette.requests import Request

from app.database.models import SessionDep
from app.dependencies import FRONTEND_URL, limiter, RedisDep, RESET_LINK_LIFETIME_MINUTES, PROJECT_NAME
from app.helpers.auth_helpers import is_email, get_user_by_email
from app.helpers.general_helpers import SimpleMessage, send_email
from . import router


class RequestResetPasswordFormular(BaseModel):
    email: Annotated[str, StringConstraints(max_length=255)]
    redirect_path: Annotated[str, StringConstraints(max_length=255)]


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
        form: Annotated[RequestResetPasswordFormular, Form()], request: Request, session: SessionDep,
        redis_client: RedisDep
) -> SimpleMessage:
    if not is_email(form.email):
        raise HTTPException(status_code=422, detail="Ungültige E-Mail")

    user = get_user_by_email(form.email, session)
    if not user:
        return SimpleMessage(message="Falls die E-Mail bei uns hinterlegt ist, haben wir dir eine E-Mail gesendet!")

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
            {"TIMER": RESET_LINK_LIFETIME_MINUTES, "LINK": link_to_reset, "PERSON_NAME": user.name},
        )
    except Exception as err:
        await redis_client.delete(f"password_reset:{token}")
        raise HTTPException(status_code=500, detail=f"Fehler beim senden der mail: {str(err)}")

    return SimpleMessage(message="Falls die E-Mail bei uns hinterlegt ist, haben wir dir eine E-Mail gesendet!")
