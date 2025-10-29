from fastapi import APIRouter

router = APIRouter(prefix="/auth")

from . import routest_signup, routes_login, routes_refresh, routes_logout  # noqa
