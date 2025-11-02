from fastapi import APIRouter

router = APIRouter(prefix="/recipes")

from . import (
    routes_recipe_add,
    routes_recipe_add_picture,
    routes_recipe_edit,
    routes_recipe_get,
    routes_recipe_get_picture,
    routes_recipe_delete,
    routes_recipe_delete_single_picture,
)
