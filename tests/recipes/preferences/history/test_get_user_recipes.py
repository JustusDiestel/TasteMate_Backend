from starlette import status


def test_get_users_recipes(logged_in_client, session):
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

    # --- /favourites abrufen ---
    resp_fav = logged_in_client.get("/user/recipes")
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


def test_get_user_recipes_empty(logged_in_client):
    """Gibt eine leere Liste zurück, wenn der User keine Rezepte hat."""
    resp = logged_in_client.get("/user/recipes")
    assert resp.status_code == status.HTTP_200_OK
    assert resp.json() == []
