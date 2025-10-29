from typing import List

from sqlalchemy.exc import IntegrityError
from sqlmodel import select
from starlette import status
from starlette.exceptions import HTTPException
from starlette.requests import Request

from app.database.models import SessionDep, RecipeDB, IngredientDB, StepDB
from app.dependencies import PROJECT_NAME, limiter
from app.helpers.auth_helpers import user_dep
from app.helpers.recipe_helper import RecipeIdResponse, RecipeCreate, IngredientCreate, StepCreate
from app.routers.recipe.routes_recipe_add import add_tags_to_recipe, add_ingredients_to_recipe, add_steps_to_recipe
from . import router


@router.put(
    "/edit/{recipe_id}",
    tags=["recipe"],
    summary=f"Edit a specific recipe from {PROJECT_NAME} for the logged user. "
    f"!Requires all Values, even the ones not changed!",
    response_model=RecipeIdResponse,
    description="Edit a Recipe !Requires all Values, even the ones not changed!",
)
@limiter.limit("10/minute")
async def edit_recipe(
    edited_recipe_Data: RecipeCreate,
    session: SessionDep,
    request: Request,
    user: user_dep,
    recipe_id: int,
) -> RecipeIdResponse:

    # --- check recipe ownership ---
    recipe = session.scalar(select(RecipeDB).where(RecipeDB.id == recipe_id, RecipeDB.user_id == user.id))

    if not recipe:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Recipe either not or no ownership")

    # --- Overwrite Values ---
    recipe.title = edited_recipe_Data.title
    recipe.description = edited_recipe_Data.description

    # --- Overwrite/Reuse Tags ---
    recipe.tags.clear()
    if edited_recipe_Data.tags is not None:
        add_tags_to_recipe(session, recipe, edited_recipe_Data.tags)

    # --- Removing not used Ingredients ---
    current_ings_db = recipe.ingredients
    new_ings = edited_recipe_Data.ingredients

    delete_ing = []
    for ing_db in current_ings_db:
        if not dbing_is_in_new_ings_list(ing_db, new_ings):
            delete_ing.append(ing_db)
    for ing_db in delete_ing:
        session.delete(ing_db)
        recipe.ingredients.remove(ing_db)

    # --- Adding new Ingredients ---
    with session.no_autoflush:
        recipe.ingredients.clear()
        add_ingredients_to_recipe(session=session, recipe=recipe, ings=edited_recipe_Data.ingredients)

    # --- updating steps ---
    for step_db in recipe.steps:
        session.delete(step_db)
    with session.no_autoflush:
        recipe.steps.clear()
        add_steps_to_recipe(session=session, recipe=recipe, steps=edited_recipe_Data.steps)

    try:
        session.commit()
        session.refresh(recipe)
    except IntegrityError as e:
        session.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"A duplicate entry (recipe, tag, or ingredient) caused a conflict.:" f"{e}",
        )

    if recipe.id is None:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Recipe ID was None after creation.",
        )

    return RecipeIdResponse(recipe_id=recipe.id)


def step_equals_db_step(step: StepCreate, dbstep: StepDB) -> bool:
    return (
        step.number == dbstep.number
        and step.description == dbstep.description
        and step.time_minutes == dbstep.time_minutes
    )


def dbing_is_in_new_ings_list(dbing: IngredientDB, ingList: List[IngredientCreate]) -> bool:
    for ing in ingList:
        if ing.name == dbing.name and ing.unit == dbing.unit and ing.amount == dbing.amount:
            return True
    return False


def ing_is_in_current_ings_db(ing: IngredientCreate, ings_db: List[IngredientDB]) -> bool:
    for dbing in ings_db:
        if ing.name == dbing.name and ing.unit == dbing.unit and ing.amount == dbing.amount:
            return True
    return False
