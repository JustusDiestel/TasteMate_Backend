import json
from datetime import timedelta
from unittest.mock import AsyncMock, patch

import pytest
from fastapi import status
from sqlmodel import select

from app.database.models import UserDB


@pytest.mark.asyncio
@patch("app.helpers.general_helpers.send_email", new_callable=AsyncMock)
async def test_signup_invalid_email(mock_send_email, client):
    response = client.post(
        "/auth/signup",
        data={
            "email": "invalidemail",
            "name": "user_123",
            "redirect_path": "/welcome/",
        },
    )
    assert response.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT
    assert "Ungültige E-Mail" in response.text


@pytest.mark.asyncio
@patch("app.helpers.general_helpers.send_email", new_callable=AsyncMock)
async def test_signup_invalid_username(mock_send_email, client):
    response = client.post(
        "/auth/signup",
        data={
            "email": "test@example.com",
            "name": "invalid user",
            "redirect_path": "/welcome/",
        },
    )
    assert response.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT
    assert "Username darf nur" in response.text


@pytest.mark.asyncio
async def test_create_password_success(client, session, redis_client):
    token = "test-token"
    data = {"email": "newuser@example.com", "name": "user123"}
    await redis_client.setex(f"password_reset:{token}", time=timedelta(minutes=10), value=json.dumps(data))

    response = client.post(
        "/auth/password/create",
        data={"token": token, "password": "SuperSecret123!"},
    )

    print(response.json())
    assert response.status_code == 200
    assert "Password wurde erfolgreich gesetzt" in response.json()["message"]

    result = session.exec(select(UserDB).where(UserDB.email == data["email"])).first()
    assert result is not None


@pytest.mark.asyncio
async def test_create_password_token_not_found(client, redis_client):
    response = client.post(
        "/auth/password/create",
        data={"token": "invalidtoken", "password": "1234"},
    )
    assert response.status_code == 404
    assert "Token not found" in response.text
