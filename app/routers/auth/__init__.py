from fastapi import APIRouter

router = APIRouter(prefix="/auth")

from . import routes_signup, routes_email_confirm, routes_login, routes_refresh, routes_logout  # noqa
