import os
import shutil

import pytest
from sqlmodel import select

from app.database.models import RecipeDB, PictureDB, StepDB, IngredientDB, IngredientNameDB


@pytest.fixture(autouse=True)
def cleanup_fs():
    yield
    base = os.path.join("recipe", "pictures")
    if os.path.exists(base):
        shutil.rmtree(base)


def create_recipe_with_assets(session, test_user):
    # Erstelle Recipe mit Pflichtfeldern
    recipe = RecipeDB(user_id=test_user.user_id, title="Test Recipe")
    session.add(recipe)
    session.commit()
    session.refresh(recipe)

    # IngredientName erzeugen (wichtig!)
    name = IngredientNameDB(name="Test Ingredient")
    session.add(name)
    session.commit()
    session.refresh(name)

    # Beispiel-Verzeichnis + Datei
    dir_path = os.path.join("recipe", "pictures", str(recipe.id))
    os.makedirs(dir_path, exist_ok=True)
    file_path = os.path.join(dir_path, "image.jpg")
    with open(file_path, "wb") as f:
        f.write(b"dummy")

    # Picture-Eintrag
    pic = PictureDB(recipe_id=recipe.id, url="image.jpg")
    session.add(pic)

    # Step-Eintrag
    step = StepDB(recipe_id=recipe.id, description="Test step", number=1)
    session.add(step)

    # Ingredient-Eintrag (mit existierendem name_id)
    ing = IngredientDB(recipe_id=recipe.id, amount=1, name_id=name.id)
    session.add(ing)

    session.commit()
    return recipe, dir_path


def test_delete_recipe_success(session, logged_in_client, test_user):
    recipe, dir_path = create_recipe_with_assets(session, test_user)

    resp = logged_in_client.delete("/recipes/delete", params={"recipe_id": recipe.id})
    assert resp.status_code == 200
    data = resp.json()
    assert "message" in data
    assert f"Recipe {recipe.id} deleted successfully" in data["message"]

    # Prüfe DB-Löschung
    deleted = session.scalar(select(RecipeDB).where(RecipeDB.id == recipe.id))
    assert deleted is None

    # Prüfe Dateisystem-Löschung
    assert not os.path.exists(dir_path)


def test_delete_recipe_not_found(logged_in_client):
    resp = logged_in_client.delete("/recipes/delete", params={"recipe_id": 9999999})
    assert resp.status_code == 404
    data = resp.json()
    assert data.get("detail") == "Recipe not found"
