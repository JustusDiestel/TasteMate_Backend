from starlette import status
from starlette.requests import Request

from . import router
from ...dependencies import limiter
from ...helpers.auth_helpers import user_dep, UserData


@router.get(
    "/info",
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
