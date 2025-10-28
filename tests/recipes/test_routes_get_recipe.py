from starlette import status


def test_get_recipe_by_id_with_add(logged_in_client, session):
    """Erstellt ein Rezept über /recipes/add und ruft es mit /recipe wieder ab."""

    # --- Rezept über API anlegen ---
    payload = {
        "title": "GetRecipeTest",
        "description": "Ein Rezept zum Testen",
        "steps": [
            {"number": 1, "description": "Step 1", "time_minutes": 3},
            {"number": 2, "description": "Step 2", "time_minutes": 5},
        ],
        "ingredients": [
            {"name": "Flour", "unit": "g", "amount": 100.0},
            {"name": "Sugar", "unit": "g", "amount": 50.0},
        ],
        "tags": [{"name": "Dessert"}],
    }

    resp_add = logged_in_client.post("/recipes/add", json=payload)
    assert resp_add.status_code == status.HTTP_200_OK, resp_add.text
    recipe_id = resp_add.json()["recipe_id"]

    resp = logged_in_client.post(f"/recipes/preferences/like/{recipe_id}")
    assert resp.status_code == status.HTTP_200_OK

    # --- Nun den Search-Endpoint testen ---
    resp_get = logged_in_client.get(f"/recipes/info/{recipe_id}")
    assert resp_get.status_code == status.HTTP_200_OK, resp_get.text

    data = resp_get.json()
    assert data["id"] == recipe_id
    assert data["title"] == payload["title"]
    assert data["description"] == payload["description"]
    assert len(data["steps"]) == 2
    assert len(data["ingredients"]) == 2
    assert data["tags"][0]["name"] == "Dessert"
    assert data["likes"] == 1


def test_get_recipe_by_id_not_found(logged_in_client):
    """404 wenn Rezept nicht existiert"""
    resp = logged_in_client.get("/recipes/info/9999999")
    assert resp.status_code == status.HTTP_404_NOT_FOUND
    assert resp.json()["detail"] == "Recipe not found"
