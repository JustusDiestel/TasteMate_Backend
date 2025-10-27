from fastapi import APIRouter

router = APIRouter(prefix="/auth")

from . import routes_login, routes_refresh, routest_signup, routes_logout  # noqa
