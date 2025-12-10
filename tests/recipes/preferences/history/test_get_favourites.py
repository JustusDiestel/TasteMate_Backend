from starlette import status


def test_get_favourites_with_liked_recipe(logged_in_client, session):
    """Legt ein Rezept an, liked es und ruft es über /recipes/favourites ab."""

    # --- Rezept über API anlegen ---
    payload = {
        "title": "FavouriteTestRecipe",
        "description": "Ein Rezept zum Testen der Favourites",
        "steps": [
            {"number": 1, "description": "Mix", "time_minutes": 2},
            {"number": 2, "description": "Bake", "time_minutes": 10},
        ],
        "ingredients": [
            {"name": "Milk", "unit": "ml", "amount": 200.0},
            {"name": "Cocoa", "unit": "g", "amount": 50.0},
        ],
        "tags": [{"name": "Chocolate"}],
    }

    resp_add = logged_in_client.post("/recipes/add", json=payload)
    assert resp_add.status_code == status.HTTP_200_OK, resp_add.text
    recipe_id = resp_add.json()["recipe_id"]

    # --- Rezept liken ---
    resp_like = logged_in_client.post(f"/recipes/preferences/like/{recipe_id}")
    assert resp_like.status_code == status.HTTP_200_OK

    # --- /favourites abrufen ---
    resp_fav = logged_in_client.get("/recipes/preferences/history/favourites")
    assert resp_fav.status_code == status.HTTP_200_OK, resp_fav.text

    data = resp_fav.json()
    assert isinstance(data, list)
    assert len(data) >= 1

    first = data[0]
    assert "id" in first
    assert "title" in first
    assert "image_url" in first
    assert "tags" in first
    assert any("Chocolate" in t for t in first["tags"])
    assert first["title"] == "FavouriteTestRecipe"


def test_get_favourites_empty(logged_in_client):
    """Gibt eine leere Liste zurück, wenn der User keine Favourites hat."""
    resp = logged_in_client.get("/recipes/preferences/history/favourites")
    assert resp.status_code == status.HTTP_200_OK
    assert resp.json() == []
