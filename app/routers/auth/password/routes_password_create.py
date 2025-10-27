import json
from typing import Annotated

from fastapi import Form
from pydantic import BaseModel, StringConstraints
from sqlalchemy.exc import SQLAlchemyError
from starlette import status
from starlette.exceptions import HTTPException
from starlette.requests import Request
from werkzeug.security import generate_password_hash

from app.database.models import SessionDep, UserDB, UserRole
from app.dependencies import limiter, RedisDep, get_logger
from app.helpers.auth_helpers import get_user_by_email, get_user_by_name
from app.helpers.general_helpers import SimpleMessage
from . import router


class PasswordCreateFormData(BaseModel):
    password: Annotated[str, StringConstraints(max_length=255)]
    token: Annotated[str, StringConstraints(max_length=255)]


@router.post(
    "/create",
    tags=["password"],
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
