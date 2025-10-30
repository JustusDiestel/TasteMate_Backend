from typing import List

from sqlalchemy import func, String, Integer
from sqlmodel import select, or_, cast

from app.database.models import (
    RecipeDB,
    TagDB,
    IngredientDB,
    IngredientNameDB,
    RecipeTagLinkDB,
    SessionDep,
)
from app.helpers.auth_helpers import user_dep
from app.helpers.recipe_helper import RecipeDetail, RecipeSearchRequest
from app.routers.recipe.routes_recipe_get import build_recipe_detail, get_like_count
from . import router


@router.post(
    "/recipe",
    tags=["recipe"],
    summary=(
        "Als Benutzer möchte ich die gelikten Rezepte nach bestimmten Kriterien durchsuchen können, "
        "damit ich schnell etwas finde, das zu meinen Vorlieben passt. "
        "Ich kann nach Stichworten oder Tags suchen (z. B. „vegan“, „Pasta“). "
        "Ich habe Filterfunktionen für alle relevanten Eigenschaften eines Rezeptes. "
        "Die Ergebnisse zeigen nur relevante Rezepte an."
    ),
    response_model=List[RecipeDetail],
)
async def search_recipes(
    request: RecipeSearchRequest,
    session: SessionDep,
    user: user_dep,
) -> List[RecipeDetail]:
    stmt = select(RecipeDB)

    if request.keywords:
        keyword_pattern = f"%{request.keywords.lower()}%"
        stmt = stmt.where(
            or_(
                func.lower(RecipeDB.title).like(keyword_pattern),
                func.lower(RecipeDB.description).like(keyword_pattern),
            )
        )

    if request.tags:
        stmt = (
            stmt.join(RecipeTagLinkDB, cast(RecipeTagLinkDB.recipe_id, Integer) == cast(RecipeDB.id, Integer))
            .join(TagDB, cast(TagDB.id, Integer) == RecipeTagLinkDB.tag_id)
            .where(cast(TagDB.name, String).in_(request.tags))
        )

    if request.ingredients:
        stmt = (
            stmt.join(IngredientDB, cast(IngredientDB.recipe_id, Integer) == RecipeDB.id)
            .join(IngredientNameDB, cast(IngredientNameDB.id, Integer) == IngredientDB.name_id)
            .where(cast(IngredientNameDB.name, String).in_(request.ingredients))
        )

    recipes = session.exec(stmt).all()

    # Nach Like-Zahl filtern
    if request.total_Likes:
        recipes = [
            r for r in recipes
            if get_like_count(session, r.id or 0) >= request.total_Likes
        ]

    return [build_recipe_detail(session, r.id or 0) for r in recipes]  # Wer das ließt hats weit gebracht
