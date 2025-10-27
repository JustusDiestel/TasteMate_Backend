import time

from sqlmodel import select
from starlette import status

from app.database.models import RecipeLikeDislikeDB, LikeStatus


def test_like_recipe(logged_in_client, session):
    """User can like a recipe."""
    recipe_payload = {
        "title": "Likeable Recipe",
        "description": "A recipe to be liked",
        "steps": [{"number": 1, "description": "Cook it", "time_minutes": 10}],
        "ingredients": [{"name": "Tomato", "unit": "pcs", "amount": 2}],
    }

    resp = logged_in_client.post("/recipes/add", json=recipe_payload)
    assert resp.status_code == status.HTTP_200_OK
    recipe_id = resp.json()["recipe_id"]

    # --- like recipe ---
    resp = logged_in_client.post(f"/recipes/preferences/like/{recipe_id}")
    assert resp.status_code == status.HTTP_200_OK

    # --- verify in DB ---
    db_entry = session.scalar(select(RecipeLikeDislikeDB).where(RecipeLikeDislikeDB.recipe_id == recipe_id))
    assert db_entry is not None
    assert db_entry.like_status == LikeStatus.LIKE


def test_update_like_to_dislike(logged_in_client, session):
    """User can change like to dislike via PUT."""
    payload = {
        "title": "Change Reaction Recipe",
        "steps": [{"number": 1, "description": "Mix stuff", "time_minutes": 5}],
        "ingredients": [{"name": "Water", "unit": "ml", "amount": 50}],
    }

    resp = logged_in_client.post("/recipes/add", json=payload)
    recipe_id = resp.json()["recipe_id"]

    # --- like first ---
    logged_in_client.post(f"/recipes/preferences/like/{recipe_id}")

    # --- update to dislike ---
    resp = logged_in_client.put(f"/recipes/preferences/dislike/{recipe_id}")
    assert resp.status_code == status.HTTP_200_OK

    # --- verify in DB ---
    db_entry = session.scalar(select(RecipeLikeDislikeDB).where(RecipeLikeDislikeDB.recipe_id == recipe_id))
    assert db_entry.like_status == LikeStatus.DISLIKE


def test_like_nonexistent_recipe(logged_in_client, session):
    """Should return 404 if recipe does not exist."""
    resp = logged_in_client.post("/recipes/preferences/like/999999")
    assert resp.status_code == status.HTTP_404_NOT_FOUND
    assert "not found" in resp.text.lower()


def test_like_recipe_twice_same_status(logged_in_client, session):
    """Second like with same status should just update timestamp."""
    payload = {
        "title": "Double Like Recipe",
        "steps": [{"number": 1, "description": "Mix again", "time_minutes": 5}],
        "ingredients": [{"name": "Sugar", "unit": "g", "amount": 50}],
    }

    resp = logged_in_client.post("/recipes/add", json=payload)
    recipe_id = resp.json()["recipe_id"]

    # --- first like ---
    logged_in_client.post(f"/recipes/preferences/like/{recipe_id}")

    # --- fetch timestamp ---
    first_entry = session.scalar(select(RecipeLikeDislikeDB).where(RecipeLikeDislikeDB.recipe_id == recipe_id))
    old_changed_at = first_entry.changed_at

    time.sleep(0.01)
    session.expire_all()

    # --- second like ---
    resp2 = logged_in_client.put(f"/recipes/preferences/like/{recipe_id}")
    assert resp2.status_code == status.HTTP_200_OK

    # --- verify same status but newer timestamp ---
    updated_entry = session.scalar(select(RecipeLikeDislikeDB).where(RecipeLikeDislikeDB.recipe_id == recipe_id))
    assert updated_entry.like_status == LikeStatus.LIKE
    assert updated_entry.changed_at > old_changed_at
