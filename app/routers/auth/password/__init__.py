from fastapi import APIRouter

router = APIRouter(prefix="/auth/password")

from . import routes_password_reset, routes_password_forgot, routes_password_create  # noqa
