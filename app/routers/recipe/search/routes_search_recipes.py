from typing import List

from fastapi import Depends
from sqlalchemy import func, String, Integer
from sqlmodel import select, or_, cast
from starlette.requests import Request

from app.database.models import (
    RecipeDB,
    TagDB,
    IngredientDB,
    IngredientNameDB,
    RecipeTagLinkDB,
    SessionDep,
)
from app.dependencies import limiter
from app.helpers.recipe_helper import RecipeDetail, RecipeSearchRequest
from app.routers.recipe.routes_recipe_get import build_recipe_detail, get_like_count
from . import router


@router.get(
    "/recipe",
    tags=["search"],
    summary="Search Recipes",
    description=(
            "Search for recipes based on keywords, tags, ingredients, and minimum like count."
    ),
    response_model=List[RecipeDetail],
)
@limiter.limit("60/minute")
async def search_recipes(
        request: Request,
        session: SessionDep,
        recipe_request: RecipeSearchRequest = Depends(),
) -> List[RecipeDetail]:
    stmt = select(RecipeDB)

    if recipe_request.keywords:
        keyword_pattern = f"%{recipe_request.keywords.lower()}%"
        stmt = stmt.where(
            or_(
                func.lower(RecipeDB.title).like(keyword_pattern),
                func.lower(RecipeDB.description).like(keyword_pattern),
            )
        )

    if recipe_request.tags:
        stmt = (
            stmt.join(RecipeTagLinkDB, cast(RecipeTagLinkDB.recipe_id, Integer) == cast(RecipeDB.id, Integer))
            .join(TagDB, cast(TagDB.id, Integer) == RecipeTagLinkDB.tag_id)
            .where(cast(TagDB.name, String).in_(recipe_request.tags))
        )

    if recipe_request.ingredients:
        stmt = (
            stmt.join(IngredientDB, cast(IngredientDB.recipe_id, Integer) == RecipeDB.id)
            .join(IngredientNameDB, cast(IngredientNameDB.id, Integer) == IngredientDB.name_id)
            .where(cast(IngredientNameDB.name, String).in_(recipe_request.ingredients))
        )

    recipes = session.exec(stmt).all()

    # Nach Like-Zahl filtern
    if recipe_request.total_Likes:
        recipes = [r for r in recipes if get_like_count(session, r.id or 0) >= recipe_request.total_Likes]

    return [build_recipe_detail(session, r.id or 0) for r in recipes]  # Wer das ließt hats weit gebracht
