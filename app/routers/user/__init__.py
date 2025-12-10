from fastapi import APIRouter

router = APIRouter(prefix="/user")

from . import (
    routes_user,  # noqa
    routes_get_user_like_history,  # noqa
    routes_swipe_feed,  # noga
    route_get_user_recipes,  # noqa
)
