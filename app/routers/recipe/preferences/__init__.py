from fastapi import APIRouter

router = APIRouter(prefix="/recipes/preferences")

from . import routes_recipe_preferences_like_dislike  # noqa
