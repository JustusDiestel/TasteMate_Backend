import os
import shutil

from sqlalchemy.exc import IntegrityError, InvalidRequestError
from sqlmodel import select
from starlette import status
from starlette.exceptions import HTTPException
from starlette.requests import Request

from app.database.models import SessionDep, RecipeDB, RecipeLikeDislikeDB
from app.dependencies import PROJECT_NAME, limiter
from app.helpers.auth_helpers import user_dep
from app.helpers.general_helpers import SimpleMessage
from . import router


@router.delete(
    "/delete/{recipe_id}",
    tags=["recipe"],
    summary=f"Delete a specific recipe from {PROJECT_NAME} for the logged user",
    response_model=SimpleMessage,
    description="Delete a Recipe",
)
@limiter.limit("60/minute")
async def delete_recipe(
    session: SessionDep,
    request: Request,
    user: user_dep,
    recipe_id: int,
) -> SimpleMessage:
    # --- check recipe ownership ---
    recipe = session.scalar(select(RecipeDB).where(RecipeDB.id == recipe_id, RecipeDB.user_id == user.id))

    if not recipe:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Recipe not found")

    # --- delete recipe ---

    try:

        if not delete_picture_by_recipe_id(recipe_id):
            raise HTTPException(status_code=500, detail="Cannot delete recipe, couldn't delete pictures")

        for step in recipe.steps:
            session.delete(step)
        for ing in recipe.ingredients:
            session.delete(ing)
        for pic in recipe.pictures:
            session.delete(pic)

        # delete all likes/dislikes associated with the recipe
        likes = session.exec(select(RecipeLikeDislikeDB).where(RecipeLikeDislikeDB.recipe_id == recipe_id)).fetchall()
        for like in likes:
            session.delete(like)

        session.delete(recipe)
        session.commit()
    except InvalidRequestError as e:
        session.rollback()
        print("Recipe not attached to a session:", e)
        raise HTTPException(status_code=500, detail="Invalid delete request")
    except IntegrityError as e:
        print(e)
        session.rollback()
        raise HTTPException(status_code=400, detail="Cannot delete recipe, still referenced by other data")

    return SimpleMessage(message=f"Recipe {recipe_id} deleted successfully")


def delete_picture_by_recipe_id(recipe_id: int) -> bool:

    UPLOAD_DIR = "recipe/pictures"

    delete_directory = os.path.join(UPLOAD_DIR, str(recipe_id))

    if os.path.exists(delete_directory):
        try:
            shutil.rmtree(delete_directory)
            return True
        except FileNotFoundError:
            print(f"Fehler: Der Ordner '{delete_directory}' existiert nicht.")
        except NotADirectoryError:
            print(f"Fehler: '{delete_directory}' ist kein Verzeichnis.")
        except PermissionError:
            print(f"Fehler: Keine Berechtigung zum Löschen von '{delete_directory}'.")
        except OSError as e:
            print(f"Fehler beim Löschen von '{delete_directory}': {e}")

    return True
