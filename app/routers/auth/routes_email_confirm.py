import json
from typing import Annotated

from fastapi import Form
from pydantic import BaseModel, StringConstraints
from sqlalchemy.exc import SQLAlchemyError
from starlette import status
from starlette.exceptions import HTTPException
from starlette.requests import Request

from . import router
from ...database.models import SessionDep, UserDB, UserRole
from ...dependencies import limiter, RedisDep, get_logger
from ...helpers.auth_helpers import get_user_by_email, get_user_by_name
from ...helpers.general_helpers import SimpleMessage


class EmailConfirmFormData(BaseModel):
    token: Annotated[str, StringConstraints(max_length=255)]
    code: str


@router.post(
    "/confirm",
    tags=["auth"],
    summary="Confirm Email",
    description="Confirm E-Mail by entering Code. This will create your account",
    responses={
        status.HTTP_403_FORBIDDEN: {
            "description": "Code invalid",
        },
        status.HTTP_404_NOT_FOUND: {
            "description": "Token not Found",
        },
        status.HTTP_409_CONFLICT: {
            "description": "Email/Username already in use",
        },
    },
)
@limiter.limit("30/minute")
async def request_confirm_email(
        form: Annotated[EmailConfirmFormData, Form()], request: Request, session: SessionDep, redis_client: RedisDep
) -> SimpleMessage:
    reset_request = await redis_client.get(f"new_user:{form.token}")

    if not reset_request:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Token not found")

    data = json.loads(reset_request)
    email = data["email"]
    name = data["name"]
    code = data["code"]
    password = data["password"]

    if str(code).strip() != str(form.code).strip():
        raise HTTPException(status_code=403, detail="Code does not match")

    if get_user_by_email(email, session):
        raise HTTPException(status_code=409, detail="Email wird schon verwendet")

    if get_user_by_name(name, session):
        raise HTTPException(status_code=409, detail="Username bereits vergeben")

    try:
        user = UserDB(email=email, name=name, password=password, role=UserRole.USER)
        session.add(user)
        session.commit()
    except SQLAlchemyError as err:
        get_logger().error(f"SQLAlchemyError whilst trying to insert new User: {str(err)}")
        session.rollback()
        raise HTTPException(status_code=500, detail=f"SQLAlchemyError beim Eintragen des neuen User: {str(err)}")

    await redis_client.delete(f"new_user:{form.token}")

    return SimpleMessage(message="Account wurde erfolgreich erstellt")
