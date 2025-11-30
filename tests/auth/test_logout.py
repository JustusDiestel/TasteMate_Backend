import pytest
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
async def test_logout_clears_session(client, session, redis_client, test_user):
    """Testet, dass Logout die Redis-Session löscht."""
    # Login
    login_resp = client.post(
        "/auth/login",
        data={"username": test_user.name, "password": "password123"},
    )
    tokens = login_resp.json()
    print("Login Response:", tokens)

    # Access Token prüfen
    access_token = tokens.get("access_token")
    assert access_token, "Kein access_token in Login-Antwort!"

    # Sicherstellen, dass Session im Redis existiert
    access_key = f"session:access:{access_token}"
    assert await redis_client.exists(access_key)
    # Logout aufrufen
    logout_resp = client.delete(
        "/auth/logout", headers={"Authorization": f"Bearer {access_token}", "refresh-token": tokens["refresh_token"]}
    )

    assert logout_resp.status_code == 200
    assert logout_resp.json().get("message") == "Erfolgreich abgemeldet"

    # Prüfen, ob Session gelöscht wurde
    assert not await redis_client.exists(access_key)
