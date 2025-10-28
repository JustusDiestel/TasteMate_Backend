import pytest
from sqlmodel import select
from starlette import status

from app.database.models import (
    RecipeDB,
    IngredientDB,
    IngredientNameDB,
    UnitDB,
    StepDB, UserDB,
)


@pytest.mark.asyncio
async def test_edit_recipe_success(session, logged_in_client, test_user):
    # --- Setup ingredient/unit names (needed for FKs) ---
    flour_name = IngredientNameDB(name="Flour")
    milk_name = IngredientNameDB(name="Milk")
    g_unit = UnitDB(name="g")
    ml_unit = UnitDB(name="ml")
    session.add_all([flour_name, milk_name, g_unit, ml_unit])
    session.commit()
    session.refresh(flour_name)
    session.refresh(milk_name)
    session.refresh(g_unit)
    session.refresh(ml_unit)

    # --- Create a base recipe owned by the logged-in user ---
    recipe = RecipeDB(
        title="Old Pancake",
        description="Old description",
        user_id=test_user.user_id,
    )
    session.add(recipe)
    session.commit()
    session.refresh(recipe)

    # --- Add ingredient + step ---
    flour_ing = IngredientDB(
        recipe_id=recipe.id,
        name_id=flour_name.id,
        unit_id=g_unit.id,
        amount=100,
    )
    step = StepDB(number=1, description="Mix everything", time_minutes=2, recipe_id=recipe.id)
    session.add_all([flour_ing, step])
    session.commit()

    # --- Edited data payload ---
    new_recipe_data = {
        "title": "Updated Pancake",
        "description": "Now with more detail",
        "tags": [{"name": "vegan"}],
        "ingredients": [
            {"name": "Flour", "unit": "g", "amount": 200},
            {"name": "Milk", "unit": "ml", "amount": 100},
        ],
        "steps": [
            {"number": 1, "description": "Mix ingredients", "time_minutes": 3},
            {"number": 2, "description": "Cook", "time_minutes": 5},
        ],
    }

    # --- Send request ---
    response = logged_in_client.put(f"/recipes/edit?recipe_id={recipe.id}", json=new_recipe_data)
    assert response.status_code == status.HTTP_200_OK
    data = response.json()
    assert data["recipe_id"] == recipe.id

    # --- Validate recipe changes ---
    updated = session.scalar(select(RecipeDB).where(RecipeDB.id == recipe.id))
    session.refresh(updated)
    assert updated.title == "Updated Pancake"
    assert updated.description == "Now with more detail"

    # --- Validate ingredients ---
    ings = session.scalars(select(IngredientDB).where(IngredientDB.recipe_id == recipe.id)).all()
    assert len(ings) == 2
    flour_ing_db = next((i for i in ings if i.name.name == "Flour"), None)
    assert flour_ing_db is not None and flour_ing_db.amount == 200
    assert any(i.name.name == "Milk" for i in ings)

    # --- Validate steps ---
    steps = session.scalars(select(StepDB).where(StepDB.recipe_id == recipe.id)).all()
    assert len(steps) == 2
    assert {s.number for s in steps} == {1, 2}


@pytest.mark.asyncio
async def test_edit_recipe_not_owned(session, logged_in_client, test_user):
    """Should 404 when editing a recipe not owned by user."""
    new_user = UserDB(name=test_user.name + "-t", email=test_user.email + "t", password="pw")
    session.add(new_user)
    session.commit()
    session.refresh(new_user)
    recipe = RecipeDB(
        title="Foreign Recipe",
        description="Should not be editable",
        user_id=new_user.user_id,
    )
    session.add(recipe)
    session.commit()
    session.refresh(recipe)

    edit_data = {
        "title": "Unauthorized edit",
        "description": "Attempted overwrite",
        "tags": [],
        "ingredients": [],
        "steps": [],
    }

    response = logged_in_client.put(f"/recipes/edit?recipe_id={recipe.id}", json=edit_data)
    assert response.status_code == status.HTTP_404_NOT_FOUND
    assert "ownership" in response.json()["detail"]
