from fastapi import HTTPException
from sqlmodel import select
from starlette import status
from starlette.requests import Request

from app.database.models import RecipeLikeDislikeDB, RecipeDB
from app.helpers.recipe_helper import LikeFeed
from . import router
from ...database.models import SessionDep
from ...dependencies import limiter
from ...helpers.auth_helpers import user_dep


@router.get(
    "/swipefeed",
    tags=["user"],
    summary="Load 5 (or limit)(if existing) not liked recipes, the user can swipe",
    description="Load not liked recipes, the user can swipe",
    response_model=LikeFeed,
)
@limiter.limit("100/minute")
async def get_swipe_feed(user: user_dep, request: Request, session: SessionDep, limit: int = 5) -> LikeFeed:

    # retrieve all recipes the user has liked
    liked_recipe_ids = list(
        session.exec(select(RecipeLikeDislikeDB.recipe_id).where(RecipeLikeDislikeDB.user_id == user.id))
    )

    # select all recipes the user hasnt liked
    query = select(RecipeDB)
    if liked_recipe_ids:
        query = query.where(RecipeDB.id.not_in(liked_recipe_ids)).where(  # type: ignore[union-attr]
            RecipeDB.user_id != user.id
        )  # type: ignore[union-attr]

    unliked_recipes = list(session.exec(query.limit(limit)))

    # --- place for implementing ML or Clustering ---
    #
    # -----------------------------------------------

    if not unliked_recipes:
        raise HTTPException(status_code=status.HTTP_204_NO_CONTENT, detail="No unliked recipes available")

    like_feed = LikeFeed(LikeFeed=[])

    for entry in unliked_recipes:
        like_feed.LikeFeed.append(entry.id)  # type: ignore[arg-type]

    return like_feed
