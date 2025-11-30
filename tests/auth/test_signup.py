import json

import pytest
from sqlmodel import select

from app.database.models import UserDB


@pytest.mark.asyncio
async def test_signup_flow(monkeypatch, client, redis_client, session):
    email = "new.user@example.com"
    name = "newuser"
    password = "supersecret"

    # --- mock send_email so it NEVER runs real code ---
    async def fake_send_email(*args, **kwargs):
        return None  # absolute no-op

    monkeypatch.setattr("app.helpers.general_helpers.send_email", fake_send_email)
    monkeypatch.setattr("app.routers.auth.routes_signup.send_email", fake_send_email, raising=False)

    # --- STEP 1: signup ---
    signup_res = client.post(
        "/auth/signup",
        data={"email": email, "username": name, "password": password},  # correct field
    )
    assert signup_res.status_code == 200
    token = signup_res.json()["token"]

    # --- STEP 2: read redis data ---
    redis_key = f"new_user:{token}"
    raw_data = await redis_client.get(redis_key)
    assert raw_data is not None

    data = json.loads(raw_data)
    confirmation_code = data["code"]

    # --- STEP 3: confirm signup ---
    confirm_res = client.post(
        "/auth/confirm",
        data={"token": token, "code": str(confirmation_code)},
    )
    assert confirm_res.status_code == 200

    # --- STEP 4: verify user in DB ---
    user = session.scalar(select(UserDB).where(UserDB.email == email))
    assert user is not None
    assert user.name == name

    # --- STEP 5: redis key deleted ---
    deleted = await redis_client.get(redis_key)
    assert deleted is None
