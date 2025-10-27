import json
from typing import Annotated  # erlaubt zusätzliche Regeln an zu hängen - string + minlänge + maxlänge etc.

from fastapi import Form
from pydantic import BaseModel, StringConstraints  # Daten typisieren - wandelt eingaben automatisch für uns um
from sqlalchemy.exc import SQLAlchemyError
from starlette import status
from starlette.exceptions import HTTPException
from starlette.requests import Request
from werkzeug.security import generate_password_hash

from app.database.models import SessionDep
from app.dependencies import limiter, RedisDep, get_logger
from app.helpers.auth_helpers import get_user_by_email, is_existing_email
from app.helpers.general_helpers import SimpleMessage
from . import router


class ChangePasswordFormular(BaseModel):
    email: Annotated[str, StringConstraints(max_length=255)]
    new_password: Annotated[str, StringConstraints(max_length=255)]
    token: Annotated[str, StringConstraints(max_length=255)]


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
