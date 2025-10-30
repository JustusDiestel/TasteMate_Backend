from starlette import status


def test_search_recipes_by_keyword(logged_in_client, session):
    """Erstellt ein Rezept und sucht es über ein Stichwort."""

    payload = {
        "title": "Vegan Pasta",
        "description": "Eine leckere vegane Pasta mit Tomatensauce",
        "steps": [
            {"number": 1, "description": "Koche die Nudeln", "time_minutes": 5},
            {"number": 2, "description": "Bereite die Sauce zu", "time_minutes": 10},
        ],
        "ingredients": [
            {"name": "Nudeln", "unit": "g", "amount": 200.0},
            {"name": "Tomaten", "unit": "Stück", "amount": 3.0},
        ],
        "tags": [{"name": "Vegan"}],
    }

    # Rezept anlegen
    resp_add = logged_in_client.post("/recipes/add", json=payload)
    assert resp_add.status_code == status.HTTP_200_OK, resp_add.text
    recipe_id = resp_add.json()["recipe_id"]

    # Rezept liken
    resp_like = logged_in_client.post(f"/recipes/preferences/like/{recipe_id}")
    assert resp_like.status_code == status.HTTP_200_OK

    # Suche über Stichwort
    search_body = {"keywords": "Pasta"}
    resp_search = logged_in_client.post("/recipes/search/recipe", json=search_body)
    assert resp_search.status_code == status.HTTP_200_OK, resp_search.text

    results = resp_search.json()
    assert len(results) > 0
    assert results[0]["title"] == payload["title"]
    assert any("Pasta" in results[0]["title"] for r in results)


def test_search_recipes_by_tag(logged_in_client, session):
    """Sucht nach Rezepten anhand eines Tags."""

    payload = {
        "title": "Banana Smoothie",
        "description": "Ein gesunder Smoothie",
        "steps": [{"number": 1, "description": "Mix it!", "time_minutes": 2}],
        "ingredients": [{"name": "Banane", "unit": "Stück", "amount": 2.0}],
        "tags": [{"name": "Drink"}],
    }

    resp_add = logged_in_client.post("/recipes/add", json=payload)
    assert resp_add.status_code == status.HTTP_200_OK
    recipe_id = resp_add.json()["recipe_id"]

    logged_in_client.post(f"/recipes/preferences/like/{recipe_id}")

    search_body = {"tags": ["Drink"]}
    resp_search = logged_in_client.post("/recipes/search/recipe", json=search_body)
    assert resp_search.status_code == status.HTTP_200_OK
    data = resp_search.json()

    assert len(data) > 0
    assert data[0]["tags"][0]["name"] == "Drink"


def test_search_recipes_by_ingredient(logged_in_client, session):
    """Sucht nach Rezepten anhand einer Zutat."""

    payload = {
        "title": "Chocolate Cake",
        "description": "Mit dunkler Schokolade",
        "steps": [{"number": 1, "description": "Backen", "time_minutes": 30}],
        "ingredients": [{"name": "Schokolade", "unit": "g", "amount": 200.0}],
        "tags": [{"name": "Dessert"}],
    }

    resp_add = logged_in_client.post("/recipes/add", json=payload)
    assert resp_add.status_code == status.HTTP_200_OK
    recipe_id = resp_add.json()["recipe_id"]

    logged_in_client.post(f"/recipes/preferences/like/{recipe_id}")

    search_body = {"ingredients": ["Schokolade"]}
    resp_search = logged_in_client.post("/recipes/search/recipe", json=search_body)
    assert resp_search.status_code == status.HTTP_200_OK

    results = resp_search.json()
    assert len(results) == 1
    assert results[0]["title"] == payload["title"]
    assert "Schokolade" in [i["name"] for i in results[0]["ingredients"]]


def test_search_recipes_no_results(logged_in_client, session):
    """Kein Treffer bei Suchkriterien."""

    search_body = {"keywords": "NichtVorhanden"}
    resp_search = logged_in_client.post("/recipes/search/recipe", json=search_body)
    assert resp_search.status_code == status.HTTP_200_OK
    assert resp_search.json() == []
