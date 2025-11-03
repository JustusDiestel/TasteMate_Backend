import pytest
from starlette import status
from app.database.models import RecipeDB, UserRole, UserDB


###############################################################
# Unit test – recipe update logic
###############################################################
def test_update_recipe_fields(session):
    """Test that recipe fields can be updated in DB directly."""
    # create dummy user (needed for FK)
    user = UserDB(name="dummy", email="dummy@test.de", password="x")
    session.add(user)
    session.commit()
    session.refresh(user)

    recipe = RecipeDB(
        title="Old title",
        description="Old desc",
        ingredients=[],
        steps=[],
        user_id=user.user_id,
    )
    session.add(recipe)
    session.commit()
    session.refresh(recipe)

    # simulate update
    recipe.title = "New title"
    recipe.description = "New desc"
    session.add(recipe)
    session.commit()
    session.refresh(recipe)

    assert recipe.title == "New title"
    assert recipe.description == "New desc"


###############################################################
# Integration test – PUT /admin/recipes/{id} as admin
###############################################################
@pytest.mark.asyncio
async def test_admin_can_update_recipe(logged_in_admin_client, session, test_user):
    """Ensure admin can update any recipe."""
    test_user.role = UserRole.ADMIN
    session.add(test_user)
    session.commit()
    session.refresh(test_user)

    recipe = RecipeDB(
        title="Old",
        description="Old desc",
        ingredients=[],
        steps=[],
        user_id=test_user.user_id,
    )
    session.add(recipe)
    session.commit()
    session.refresh(recipe)

    payload = {"title": "New title", "description": "Better desc"}
    response = logged_in_admin_client.put(f"/admin/recipes/{recipe.id}", json=payload)

    assert response.status_code == status.HTTP_200_OK, response.text
    data = response.json()

    assert data["title"] == "New title"
    assert data["description"] == "Better desc"
    # use `id` (router returns id not recipe_id)
    assert data["recipe_id"] == recipe.id
    assert data["user_id"] == test_user.user_id


###############################################################
# Integration test – forbidden if not admin
###############################################################
@pytest.mark.asyncio
async def test_update_recipe_forbidden_if_not_admin(logged_in_client, session, test_user):
    """Ensure normal users cannot use admin endpoint."""
    test_user.role = UserRole.USER
    session.add(test_user)
    session.commit()
    session.refresh(test_user)

    recipe = RecipeDB(
        title="Original",
        description="desc",
        ingredients=[],
        steps=[],
        user_id=test_user.user_id,
    )
    session.add(recipe)
    session.commit()
    session.refresh(recipe)

    payload = {"title": "Should not update"}
    response = logged_in_client.put(f"/admin/recipes/{recipe.id}", json=payload)

    assert response.status_code == status.HTTP_403_FORBIDDEN
