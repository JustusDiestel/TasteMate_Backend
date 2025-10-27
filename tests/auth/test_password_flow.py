from unittest.mock import AsyncMock, patch

import pytest
from fastapi import status
from sqlmodel import SQLModel

from app.database.models import UserDB


@pytest.fixture(autouse=True)
def clean_database(engine):
    """Leert die Datenbank nach jedem Test."""
    SQLModel.metadata.drop_all(engine)
    SQLModel.metadata.create_all(engine)
    yield


@pytest.mark.asyncio
@patch("app.helpers.general_helpers.send_email", new_callable=AsyncMock)
async def test_req_reset_invalid_email(mock_send_email, client):
    response = client.post(
        "/auth/password/forgot",
        data={"email": "invalidemail", "redirect_path": "/password/"},
    )
    assert response.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT
    assert "Ungültige E-Mail" in response.text


@pytest.mark.asyncio
@patch("app.helpers.general_helpers.send_email", new_callable=AsyncMock)
async def test_req_reset_email_not_found(mock_send_email, client):
    response = client.post(
        "/auth/password/forgot",
        data={"email": "notfound@example.com", "redirect_path": "/password/"},
    )
    assert response.status_code == 200
    assert "Falls die E-Mail bei uns hinterlegt ist" in response.text


@pytest.mark.asyncio
@patch("app.routers.auth.password.routes_password_forgot.send_email", new_callable=AsyncMock)
async def test_req_reset_success(mock_send_email, client, redis_client, session):
    # Testuser anlegen
    user = UserDB(email="password@example.com1", name="resetuser", password="oldpass")
    session.add(user)
    session.commit()

    response = client.post(
        "/auth/password/forgot",
        data={"email": "password@example.com1", "redirect_path": "/password/"},
    )

    assert response.status_code == 200
    assert "Falls die E-Mail bei uns hinterlegt ist" in response.text
    mock_send_email.assert_awaited()


@pytest.mark.asyncio
async def test_reset_password_token_not_found(client):
    response = client.post(
        "/auth/password/reset",
        data={
            "email": "password@example.com3",
            "new_password": "NewPass123!",
            "repeat_new_password": "NewPass123!",
            "redirect_path": "/password/",
            "token": "invalid-token",
        },
    )
    assert response.status_code == 404
    assert "Token not found" in response.text
