import pytest
from sqlmodel import Session
from starlette import status

from app.database.models import RecipeDB, RecipeLikeDislikeDB, LikeStatus


@pytest.fixture
def sample_recipes(session: Session, test_user):
    """Erstellt mehrere Beispielrezepte, die dem Testuser gehören."""
    recipes = [RecipeDB(title=f"Recipe {i}", description=f"Desc {i}", user_id=test_user.user_id) for i in range(1, 8)]
    session.add_all(recipes)
    session.commit()
    return recipes


def test_get_swipe_feed_returns_unliked_recipes(logged_in_client, session, sample_recipes, test_user):
    """User bekommt nur Rezepte, die er noch nicht geliked hat."""
    # Like ein Rezept vorab
    liked = RecipeLikeDislikeDB(
        user_id=test_user.user_id,
        recipe_id=sample_recipes[0].id,
        like_status=LikeStatus.LIKE,
    )
    session.add(liked)
    session.commit()

    response = logged_in_client.get("/user/swipefeed?limit=5")
    assert response.status_code in [status.HTTP_200_OK, status.HTTP_204_NO_CONTENT]
    if response.status_code == status.HTTP_200_OK:
        data = response.json()

        assert "LikeFeed" in data
        assert all(rid != sample_recipes[0].id for rid in data["LikeFeed"])
        assert len(data["LikeFeed"]) <= 5


def test_get_swipe_feed_limit_parameter(logged_in_client, session, sample_recipes):
    """Der limit-Parameter wird berücksichtigt."""
    response = logged_in_client.get("/user/swipefeed?limit=2")
    assert response.status_code == status.HTTP_200_OK
    data = response.json()
    assert len(data["LikeFeed"]) == 2


def test_get_swipe_feed_no_unliked_recipes(logged_in_client, session, sample_recipes, test_user):
    """Wenn User alles geliked hat, kommt 204."""
    for recipe in sample_recipes:
        session.add(
            RecipeLikeDislikeDB(
                user_id=test_user.user_id,
                recipe_id=recipe.id,
                like_status=LikeStatus.LIKE,
            )
        )
    session.commit()

    response = logged_in_client.get("/user/swipefeed")
    assert response.status_code == status.HTTP_204_NO_CONTENT


def test_get_swipe_feed_empty_db(logged_in_client, session):
    """Wenn keine Rezepte existieren, kommt 204."""
    response = logged_in_client.get("/user/swipefeed")
    assert response.status_code == status.HTTP_204_NO_CONTENT
