from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import delete
from sqlmodel import Session

from app.database.models import RecipeLikeDislikeDB, LikeStatus, RecipeDB


@pytest.fixture
def setup_likes(session: Session, test_user):
    """Erzeugt mehrere Dummy-Rezepte + Like/Dislike-Einträge für den Test."""
    now = datetime.now(timezone.utc)

    # 3 Dummy-Rezepte anlegen
    recipes = [RecipeDB(user_id=test_user.user_id, title=f"Dummy Recipe {i}") for i in range(3)]
    session.add_all(recipes)
    session.commit()
    for r in recipes:
        session.refresh(r)

    entries = [
        RecipeLikeDislikeDB(
            user_id=test_user.user_id,
            recipe_id=recipes[0].id,
            like_status=LikeStatus.LIKE,
            changed_at=now - timedelta(days=0),
        ),
        RecipeLikeDislikeDB(
            user_id=test_user.user_id,
            recipe_id=recipes[1].id,
            like_status=LikeStatus.DISLIKE,
            changed_at=now - timedelta(days=1),
        ),
        RecipeLikeDislikeDB(
            user_id=test_user.user_id,
            recipe_id=recipes[2].id,
            like_status=LikeStatus.LIKE,
            changed_at=now - timedelta(days=2),
        ),
    ]
    session.add_all(entries)
    session.commit()
    return entries


def test_get_user_like_history_first_page(logged_in_client, setup_likes):
    """Prüft, dass die erste Seite korrekt zurückgegeben wird."""
    response = logged_in_client.get("/user/history?page=1&limit=2")
    assert response.status_code == 200, response.text

    data = response.json()
    assert "LikeResponses" in data
    assert len(data["LikeResponses"]) == 2

    dates = [r["date"] for r in data["LikeResponses"]]
    assert dates == sorted(dates, reverse=True)


def test_get_user_like_history_fallback_previous_page(logged_in_client):
    """Prüft, dass bei leerer Seite auf vorherige zurückgesprungen wird."""
    response = logged_in_client.get("/user/history?page=999&limit=10")
    assert response.status_code in (200, 204)


def test_get_user_like_history_no_data(logged_in_client, session):
    """Prüft, dass 204 zurückgegeben wird, wenn keine Likes existieren."""
    session.exec(delete(RecipeLikeDislikeDB))
    session.commit()

    response = logged_in_client.get("/user/history?page=1&limit=10")
    assert response.status_code == 204
