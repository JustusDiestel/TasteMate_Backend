from typing import List, Optional, Annotated

from fastapi import Depends, Query, HTTPException
from sqlalchemy import func, String, Integer
from sqlmodel import select, or_, cast
from starlette import status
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


def search_query_params(
        keywords: Optional[str] = None,
        tags: Annotated[List[str] | None, Query()] = None,
        ingredients: Optional[list[str]] = Query(None),
        total_likes: Annotated[int | None, Query()] = None,
) -> RecipeSearchRequest:
    return RecipeSearchRequest(
        keywords=keywords,
        tags=tags,
        ingredients=ingredients,
        total_Likes=total_likes,
    )


@router.get(
    "/recipe",
    tags=["search"],
    summary="Search Recipes",
    description="Search for recipes based on keywords, tags, ingredients, and minimum like count.",
    response_model=List[RecipeDetail],
    responses={
        status.HTTP_404_NOT_FOUND: {"description": "Recipe not found"},
        status.HTTP_400_BAD_REQUEST: {"description": "At least one keyword or tag or ingredient must be specified."},
    },
)
@limiter.limit("60/minute")
async def search_recipes(
        request: Request,
        session: SessionDep,
        recipe_request: RecipeSearchRequest = Depends(search_query_params),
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

    elif recipe_request.tags:
        stmt = (
            stmt.join(RecipeTagLinkDB, cast(RecipeTagLinkDB.recipe_id, Integer) == cast(RecipeDB.id, Integer))
            .join(TagDB, cast(TagDB.id, Integer) == RecipeTagLinkDB.tag_id)
            .where(cast(TagDB.name, String).in_(recipe_request.tags))
        )

    elif recipe_request.ingredients:
        stmt = (
            stmt.join(IngredientDB, cast(IngredientDB.recipe_id, Integer) == RecipeDB.id)
            .join(IngredientNameDB, cast(IngredientNameDB.id, Integer) == IngredientDB.name_id)
            .where(cast(IngredientNameDB.name, String).in_(recipe_request.ingredients))
        )

    else:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="At least one keyword or tag or ingredient must be specified.",
        )

    recipes = session.exec(stmt).all()

    # Nach Like-Zahl filtern
    if recipe_request.total_Likes:
        recipes = [r for r in recipes if get_like_count(session, r.id or 0) >= recipe_request.total_Likes]

    return [build_recipe_detail(session, r.id or 0) for r in recipes]
