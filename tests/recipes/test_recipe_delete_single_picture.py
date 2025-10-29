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
    name = session.scalar(select(IngredientNameDB).where(IngredientNameDB.name == "Test Ingredient"))
    if not name:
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


def test_delete_single_picture(session, logged_in_client, test_user):
    recipe, dir_path = create_recipe_with_assets(session, test_user)

    # Nimm ein existierendes Bild
    picture = session.scalar(select(PictureDB).where(PictureDB.recipe_id == recipe.id))
    assert picture is not None

    # Anfrage an Endpoint
    resp = logged_in_client.delete(f"/recipes/delete/picture/{recipe.id}/{picture.id}")
    assert resp.status_code == 200

    data = resp.json()
    assert "message" in data
    assert f"Picture {picture.id} deleted successfully" in data["message"]

    # Prüfe, dass das Bild in der DB gelöscht wurde
    deleted_pic = session.scalar(select(PictureDB).where(PictureDB.id == picture.id))
    assert deleted_pic is None

    # Prüfe, dass Datei entfernt wurde
    file_path = os.path.join(dir_path, f"{picture.id}.webp")
    assert not os.path.exists(file_path)
