from fastapi import APIRouter

router = APIRouter(prefix="/recipes/preferences/history")

from . import routes_history_delete, route_get_favourites
