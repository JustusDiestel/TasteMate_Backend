from datetime import datetime, timezone

from fastapi import HTTPException
from sqlmodel import select
from starlette import status
from starlette.requests import Request

from app.database.models import SessionDep, RecipeDB, LikeStatus, RecipeLikeDislikeDB
from app.dependencies import limiter, API_KEY
from app.helpers.auth_helpers import user_dep
from app.helpers.general_helpers import SimpleMessage
from . import router


@router.post(
    "/{action}/{recipe_id}",
    tags=["preferences"],
    summary="Like/Dislike a Recipe",
    description=("Create an initial like or dislike reaction to a recipe. " "Valid actions: 'like' or 'dislike'."),
    operation_id="createRecipePreference",
    responses={
        status.HTTP_404_NOT_FOUND: {"description": "Recipe not found"},
        status.HTTP_400_BAD_REQUEST: {
            "description": "Users cannot like or dislike their own recipes",
        },
    },
)
@router.put(
    "/{action}/{recipe_id}",
    tags=["preferences"],
    summary="Update Like/Dislike Reaction",
    description=("Update an existing like or dislike reaction to a recipe. " "Valid actions: 'like' or 'dislike'."),
    operation_id="updateRecipePreference",
    responses={
        status.HTTP_404_NOT_FOUND: {"description": "Recipe not found"},
        status.HTTP_400_BAD_REQUEST: {
            "description": "Users cannot like or dislike their own recipes",
        },
    },
)
@limiter.limit("60/minute")
async def set_recipe_like_status(
    action: LikeStatus,
    recipe_id: int,
    request: Request,
    session: SessionDep,
    user: user_dep,
) -> SimpleMessage:
    # --- check recipe ownership ---
    recipe = session.scalar(select(RecipeDB).where(RecipeDB.id == recipe_id))
    if not recipe:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Recipe not found")

    if recipe.user_id == user.id and API_KEY != "test":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="Users cannot like/dislike their own recipes"
        )

    # --- find if existing ---
    existing_status = session.scalar(
        select(RecipeLikeDislikeDB).where(
            RecipeLikeDislikeDB.recipe_id == recipe_id, RecipeLikeDislikeDB.user_id == user.id
        )
    )
    if existing_status:
        existing_status.like_status = action
        existing_status.changed_at = datetime.now(timezone.utc)

    else:
        existing_status = RecipeLikeDislikeDB(
            recipe_id=recipe_id, user_id=user.id, changed_at=datetime.now(timezone.utc), like_status=action
        )

    session.add(existing_status)
    session.commit()
    session.refresh(existing_status)
    return SimpleMessage(message="Recipe like status updated")
