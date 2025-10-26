import pytest
from fastapi import status  # adjust if your model lives elsewhere
from werkzeug.security import generate_password_hash

from app.database.models import UserDB


@pytest.fixture
def test_user(session):
    """Create a temporary test user and clean up afterward."""
    user = UserDB(
        email="testemail",
        name="testuser",
        password=generate_password_hash("password123"),
        role="user",
    )
    session.add(user)
    session.commit()
    session.refresh(user)

    yield user  # <-- provide user to tests

    # cleanup
    session.delete(user)
    session.commit()


@pytest.mark.asyncio
async def test_login_success(client, test_user, redis_client):
    """Test successful login with correct credentials."""
    response = client.post("/auth/login", data={"username": "testuser", "password": "password123"})

    assert response.status_code == status.HTTP_200_OK
    data = response.json()

    assert "access_token" in data
    assert "refresh_token" in data
    assert data["token_type"] == "bearer"

    # check Redis keys exist
    assert await redis_client.exists(f"session:access:{data['access_token']}")
    assert await redis_client.exists(f"session:refresh:{data['refresh_token']}")


def test_login_invalid_credentials(client, test_user):
    """Test login fails with wrong password."""
    response = client.post("/auth/login", data={"username": "testuser", "password": "wrongpassword"})

    assert response.status_code == status.HTTP_401_UNAUTHORIZED
    assert "Incorrect username or password" in response.text


@pytest.mark.asyncio
async def test_refresh_token_flow(client, test_user, redis_client):
    """Test refreshing the access token with a valid refresh token."""
    # Login first
    login_resp = client.post("/auth/login", data={"username": "testuser", "password": "password123"})
    assert login_resp.status_code == 200
    tokens = login_resp.json()

    # Refresh
    refresh_resp = client.put("/auth/refresh", headers={"refresh-token": tokens["refresh_token"]})
    assert refresh_resp.status_code == 200

    new_tokens = refresh_resp.json()
    assert new_tokens["access_token"] != tokens["access_token"]
    assert new_tokens["refresh_token"] != tokens["refresh_token"]

    # old tokens should be revoked
    assert not await redis_client.exists(f"session:access:{tokens['access_token']}")
    assert not await redis_client.exists(f"session:refresh:{tokens['refresh_token']}")


@pytest.mark.asyncio
async def test_refresh_token_invalid(client):
    """Test refresh endpoint rejects invalid tokens."""
    response = client.put("/auth/refresh", headers={"refresh-token": "invalidtoken"})
    assert response.status_code == status.HTTP_401_UNAUTHORIZED
    assert "Invalid refresh token" in response.text


@pytest.mark.asyncio
async def test_get_user_data(client, test_user):
    """Test fetching user info using a valid access token."""
    login_resp = client.post("/auth/login", data={"username": "testuser", "password": "password123"})
    tokens = login_resp.json()

    resp = client.get("/auth/user", headers={"Authorization": f"Bearer {tokens['access_token']}"})

    assert resp.status_code == 200
    data = resp.json()
    assert data["name"] == "testuser"
    assert data["id"] == test_user.user_id
    assert data["role"] == "user"


@pytest.mark.asyncio
async def test_get_user_data_invalid_token(client):
    """Test user endpoint with invalid access token."""
    resp = client.get("/auth/user", headers={"Authorization": "Bearer invalidtoken"})
    assert resp.status_code == status.HTTP_401_UNAUTHORIZED
