from fastapi import APIRouter

router = APIRouter(prefix="/user")

from . import routes_user  # noqa
