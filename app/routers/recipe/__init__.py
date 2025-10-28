from fastapi import APIRouter

router = APIRouter(prefix="/recipes")

from . import (routes_recipe_add, routes_recipe_add_picture, routes_recipe_delete_single_picture,  # noqa
               routes_recipe_delete, routes_recipe_get_picture, routes_recipe_get)  # noqa
