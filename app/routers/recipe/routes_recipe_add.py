from datetime import datetime, timezone

from sqlalchemy.exc import IntegrityError
from sqlmodel import select
from starlette import status
from starlette.exceptions import HTTPException
from starlette.requests import Request

from . import router
from ...database.models import SessionDep, RecipeDB, TagDB, IngredientNameDB, UnitDB, IngredientDB, StepDB
from ...dependencies import PROJECT_NAME, limiter
from ...helpers.auth_helpers import user_dep
from ...helpers.recipe_helper import RecipeIdResponse, RecipeCreate


@router.post(
    "/add",
    tags=["recipe"],
    summary=f"Add a new recipe to {PROJECT_NAME} for the logged user",
    response_model=RecipeIdResponse,
    description=(
            "Create a new recipe entry including its title, description, steps, ingredients, and tags. "
            "Pictures are uploaded separately via `/recipes/{id}/pictures`. "
            "If any referenced ingredient, unit, or tag already exists, it will be reused."
    ),
    responses={
        status.HTTP_409_CONFLICT: {
            "description": "Recipe with same title already exists",
        },
        status.HTTP_422_UNPROCESSABLE_CONTENT: {
            "description": "Invalid recipe data (missing or malformed fields)",
        },
    },
)
@limiter.limit("10/minute")
async def add_recipe(
        recipe_data: RecipeCreate,
        session: SessionDep,
        request: Request,
        user: user_dep,
) -> RecipeIdResponse:
    # --- check if recipe already exists ---
    existing_recipe = session.scalar(
        select(RecipeDB).where(RecipeDB.title == recipe_data.title).where(RecipeDB.user_id == user.id)
    )
    if existing_recipe:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Recipe with this title already exists.",
        )

    # --- create new recipe ---
    recipe = RecipeDB(
        user_id=user.id,
        title=recipe_data.title,
        description=recipe_data.description,
        created_at=datetime.now(timezone.utc),
    )
    session.add(recipe)
    session.flush()

    # --- handle tags (reuse existing) ---
    if recipe_data.tags is None:
        recipe_data.tags = []
    for tag in recipe_data.tags:
        tag_db = session.exec(select(TagDB).where(TagDB.name == tag.name)).first()
        if not tag_db:
            tag_db = TagDB(name=tag.name)
            session.add(tag_db)
            session.flush()

        if tag_db not in recipe.tags:
            recipe.tags.append(tag_db)

    # --- handle ingredients (reuse units/names) ---
    for ing in recipe_data.ingredients:
        # Reuse or create IngredientName and Unit
        name = session.exec(select(IngredientNameDB).where(IngredientNameDB.name == ing.name)).first()
        if not name:
            name = IngredientNameDB(name=ing.name)
            session.add(name)
            session.flush()

        unit = session.exec(select(UnitDB).where(UnitDB.name == ing.unit)).first()
        if not unit:
            unit = UnitDB(name=ing.unit)
            session.add(unit)
            session.flush()

        ingredient = IngredientDB(name=name, unit=unit, amount=ing.amount, recipe_id=recipe.id)
        session.add(ingredient)
        session.flush()
        if ingredient not in recipe.ingredients:
            recipe.ingredients.append(ingredient)
        else:
            for ing_ex in recipe.ingredients:
                if ing_ex.name == ingredient.name:
                    ing_ex.amount += ingredient.amount

    # --- add steps ---
    for step_data in recipe_data.steps:
        step = StepDB(
            number=step_data.number,
            description=step_data.description,
            time_minutes=step_data.time_minutes,
        )
        recipe.steps.append(step)

    try:
        session.commit()
        session.refresh(recipe)
    except IntegrityError:
        session.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A duplicate entry (recipe, tag, or ingredient) caused a conflict.",
        )

    if recipe.id is None:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Recipe ID was None after creation.",
        )

    return RecipeIdResponse(recipe_id=recipe.id)
