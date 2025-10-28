from typing import List

from sqlmodel import select
from starlette import status
from starlette.requests import Request

from . import router
from ...database.models import SessionDep, UserDB
from ...dependencies import limiter
from ...helpers.auth_helpers import admin_dep, FullUserData


@router.get(
    "/users",
    tags=["admin"],
    summary="Get all signed up users",
    description="Get a list of all users who have signed up to the application",
    responses={
        status.HTTP_403_FORBIDDEN: {
            "description": "You do not have permission to access this resource",
        },
    },
)
@limiter.limit("60/minute")
async def login_for_access_token(
        request: Request,
        session: SessionDep,
        admin_user: admin_dep,
) -> List[FullUserData]:
    return list(map(lambda x: convert_db_to_model(x), session.exec(select(UserDB)).all()))


def convert_db_to_model(user_db: UserDB) -> FullUserData:
    return FullUserData(
        id=user_db.user_id or -1,
        name=user_db.name,
        email=user_db.email,
        role=user_db.role,
    )
