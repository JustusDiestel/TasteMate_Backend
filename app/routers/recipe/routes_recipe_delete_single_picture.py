import os
from sqlmodel import select
from starlette import status
from starlette.exceptions import HTTPException

from app.routers.recipe import router
from ...database.models import SessionDep, RecipeDB, PictureDB
from ...dependencies import UPLOAD_DIR
from ...helpers.auth_helpers import user_dep
from ...helpers.general_helpers import SimpleMessage


@router.delete(
    "/delete/picture/{recipe_id}/{picture_id}",
    tags=["recipe"],
    summary="Delete picture from recipe",
    description=(
            "Delete one pictures from a recipe (only by owner). "
            "Each file must be a JPG, PNG, or WEBP image, "
            "Files are saved on the server and linked to the recipe."
    ),
    response_model=SimpleMessage,
    responses={
        status.HTTP_404_NOT_FOUND: {"description": "Recipe not found"},
    },
)
async def delete_picture(
        session: SessionDep,
        user: user_dep,
        recipe_id: int,
        picture_id: int,
) -> SimpleMessage:

    recipe = session.scalar(select(RecipeDB).where(RecipeDB.id == recipe_id, RecipeDB.user_id == user.id))
    if not recipe:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Recipe not found / You are not the owner")

    picture = session.scalar(select(PictureDB).where(PictureDB.id == picture_id, PictureDB.recipe_id == recipe_id))
    if not picture:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Picture not found")

    path = os.path.join(UPLOAD_DIR, str(recipe_id), f"{picture_id}.webp")
    if os.path.exists(path):
        os.remove(path)

    session.delete(picture)
    session.commit()

    return SimpleMessage(message=f"Picture {picture_id} deleted successfully")
