import pytest

from app.database.models import UserDB, UserRole
from app.routers.admin.routes_admin_users import convert_db_to_model


###############################################################
# Unit test for the converter
###############################################################
def test_convert_db_to_model_unit():
    user_db = UserDB(
        user_id=42,
        name="Alice",
        email="alice@example.com",
        password="fakehash",
        role=UserRole.ADMIN,
    )

    result = convert_db_to_model(user_db)

    assert result.id == 42
    assert result.name == "Alice"
    assert result.email == "alice@example.com"
    assert result.role == UserRole.ADMIN


###############################################################
# Integration test for GET /users
###############################################################
@pytest.mark.asyncio
async def test_get_all_users_as_admin(logged_in_client, session, test_user):
    # make the test_user an admin
    test_user.role = UserRole.ADMIN
    session.add(test_user)
    session.commit()
    session.refresh(test_user)

    # add another user to test multiple users being returned
    other_user = UserDB(
        email="bob@example.com",
        name="bob",
        password="fakehash2",
        role=UserRole.USER,
    )
    session.add(other_user)
    session.commit()
    session.refresh(other_user)

    # call the endpoint
    response = logged_in_client.get("/admin/users")

    assert response.status_code == 200
    data = response.json()

    # check structure and contents
    assert isinstance(data, list)
    assert any(u["email"] == "test@example.com" for u in data)
    assert any(u["email"] == "bob@example.com" for u in data)

    # both users should be there
    assert len(data) >= 2

    # verify essential fields
    for user in data:
        assert "id" in user
        assert "name" in user
        assert "email" in user
        assert "role" in user


@pytest.mark.asyncio
async def test_get_all_users_forbidden_if_not_admin(logged_in_client, session, test_user):
    # ensure user is not admin
    test_user.role = UserRole.USER
    session.add(test_user)
    session.commit()

    response = logged_in_client.get("/admin/users")

    # should be blocked by admin_dep dependency
    assert response.status_code == 403
