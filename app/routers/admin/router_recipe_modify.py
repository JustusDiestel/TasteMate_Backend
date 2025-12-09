from fastapi import HTTPException
from typing import Optional, List, Dict
from sqlmodel import select
from starlette import status
from starlette.requests import Request

from . import router
from ...database.models import (
    SessionDep,
    RecipeDB,
    TagDB,
    IngredientDB,
    StepDB,
    IngredientNameDB,
    UnitDB,
)
from ...helpers.auth_helpers import admin_dep
from pydantic import BaseModel


# --- Request & Response Models ---

class UpdateRecipeRequest(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    tags: Optional[List[Dict]] = None
    ingredients: Optional[List[Dict]] = None
    steps: Optional[List[Dict]] = None


class RecipeResponse(BaseModel):
    recipe_id: int
    title: str
    description: Optional[str]
    tags: List[Dict]
    ingredients: List[Dict]
    steps: List[Dict]
    user_id: int


# --- Endpoint ---

@router.put(
    "/recipes/{recipe_id}",
    tags=["admin"],
    summary="Edit a user’s recipe",
    description="Allows an admin to modify any user’s recipe",
    response_model=RecipeResponse,
    responses={
        status.HTTP_404_NOT_FOUND: {"description": "Recipe not found"},
        status.HTTP_403_FORBIDDEN: {"description": "Not authorized"},
    },
)
async def update_recipe(
    request: Request,
    recipe_id: int,
    data: UpdateRecipeRequest,
    session: SessionDep,
    admin_user: admin_dep,
) -> RecipeResponse:
    recipe = session.exec(select(RecipeDB).where(RecipeDB.id == recipe_id)).first()
    if not recipe:
        raise HTTPException(status_code=404, detail="Recipe not found")

    if data.title is not None:
        recipe.title = data.title
    if data.description is not None:
        recipe.description = data.description

    # --- update tags ---
    if data.tags is not None:
        recipe.tags.clear()
        for tag in data.tags:
            tag_db = session.exec(select(TagDB).where(TagDB.name == tag["name"])).first()
            if not tag_db:
                tag_db = TagDB(name=tag["name"])
                session.add(tag_db)
                session.flush()
            recipe.tags.append(tag_db)

    # --- update ingredients ---
    if data.ingredients is not None:
        recipe.ingredients.clear()
        for ing in data.ingredients:
            name = session.exec(select(IngredientNameDB).where(IngredientNameDB.name == ing["name"])).first()
            if not name:
                name = IngredientNameDB(name=ing["name"])
                session.add(name)
                session.flush()

            unit = session.exec(select(UnitDB).where(UnitDB.name == ing["unit"])).first()
            if not unit:
                unit = UnitDB(name=ing["unit"])
                session.add(unit)
                session.flush()

            ingredient = IngredientDB(name=name, unit=unit, amount=ing["amount"], recipe_id=recipe.id)
            session.add(ingredient)
            recipe.ingredients.append(ingredient)

    # --- update steps ---
    if data.steps is not None:
        recipe.steps.clear()
        for step in data.steps:
            step_db = StepDB(
                number=step["number"],
                description=step["description"],
                time_minutes=step.get("time_minutes"),
            )
            recipe.steps.append(step_db)

    session.add(recipe)
    session.commit()
    session.refresh(recipe)

    return RecipeResponse(
        recipe_id=recipe.id or -1,
        title=recipe.title,
        description=recipe.description or "",
        tags=[{"name": tag.name} for tag in recipe.tags],
        ingredients=[
            {
                "name": ing.name.name if ing.name else None,
                "unit": ing.unit.name if ing.unit else None,
                "amount": ing.amount,
            }
            for ing in recipe.ingredients
        ],
        steps=[
            {
                "number": step.number,
                "description": step.description,
                "time_minutes": step.time_minutes,
            }
            for step in recipe.steps
        ],
        user_id=recipe.user_id,
    )
