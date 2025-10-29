import pytest
from sqlmodel import select
from starlette import status

from app.database.models import RecipeLikeDislikeDB, LikeStatus


@pytest.mark.asyncio
async def test_clear_like_dislike_history(logged_in_client, session, test_user):
    # --- Setup: create a dummy recipe and a few like/dislike entries ---
    payload = {
        "title": "My Test Recipe",
        "description": "A simple recipe for testing",
        "steps": [
            {"number": 1, "description": "Mix ingredients", "time_minutes": 5},
            {"number": 2, "description": "Bake at 180C", "time_minutes": 30},
        ],
        "ingredients": [
            {"name": "Flour", "unit": "g", "amount": 200.0},
            {"name": "Sugar", "unit": "g", "amount": 100.0},
        ],
        "tags": [{"name": "Dessert"}],
    }

    resp = logged_in_client.post("/recipes/add", json=payload)
    assert resp.status_code == status.HTTP_200_OK, resp.text
    data = resp.json()
    assert "recipe_id" in data
    assert isinstance(data["recipe_id"], int)

    recipe_id = data["recipe_id"]
    session.flush()

    like1 = RecipeLikeDislikeDB(recipe_id=recipe_id, user_id=test_user.user_id, like_status=LikeStatus.LIKE)
    session.add(like1)
    session.commit()

    # make sure they exist
    assert session.exec(select(RecipeLikeDislikeDB).where(RecipeLikeDislikeDB.user_id == test_user.user_id)).all()

    # --- Act: call endpoint ---
    response = logged_in_client.delete("/recipes/preferences/history/clear")

    # --- Assert: endpoint result ---
    assert response.status_code == 200
    assert response.json() == {"message": "Like/Dislike history cleared"}

    # --- Verify DB cleanup ---
    remaining = session.exec(select(RecipeLikeDislikeDB).where(RecipeLikeDislikeDB.user_id == test_user.user_id)).all()
    assert remaining == []
