from fastapi import APIRouter

router = APIRouter(prefix="/recipes/search")


from . import routes_search_tags, routes_search_unit, routes_search_ingredient, routes_search_recipes, routes_explore_recipes  # noqa
