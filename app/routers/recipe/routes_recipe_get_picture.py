import os

from sqlmodel import select
from starlette import status
from starlette.exceptions import HTTPException
from starlette.requests import Request
from starlette.responses import FileResponse

from app.database.models import SessionDep, RecipeDB
from app.dependencies import limiter, UPLOAD_DIR
from app.helpers.auth_helpers import user_dep
from . import router


@router.get(
    "/picture/{recipe_id}/{picture_id}",
    tags=["recipe"],
    summary="Get a recipe picture",
    description=(
        "Retrieve a specific picture belonging to a recipe. "
        "Only accessible if the recipe and picture exist and belong to the logged-in user."
    ),
    responses={
        status.HTTP_200_OK: {"content": {"image/*": {}}},
        status.HTTP_404_NOT_FOUND: {"description": "Recipe or picture not found"},
    },
)
@limiter.limit("60/minute")
async def get_recipe_picture(
    recipe_id: int,
    picture_id: int,
    request: Request,
    session: SessionDep,
    user: user_dep,
) -> FileResponse:
    # --- check recipe ownership ---
    recipe = session.scalar(select(RecipeDB).where(RecipeDB.id == recipe_id, RecipeDB.user_id == user.id))
    if not recipe:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Recipe not found")

    # --- construct path ---
    save_directory = os.path.join(UPLOAD_DIR, str(recipe_id))
    path = os.path.join(save_directory, f"{picture_id}.webp")

    # --- find matching file ---
    if os.path.exists(path):
        return FileResponse(
            path,
            media_type=f"image/{path.split('.')[-1]}",
            filename=os.path.basename(path),
        )

    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Picture file missing on server")
