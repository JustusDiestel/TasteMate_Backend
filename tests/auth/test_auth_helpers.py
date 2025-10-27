import json

import pytest
from sqlmodel import SQLModel, Session, create_engine
from starlette import status
from starlette.exceptions import HTTPException

from app.database.models import UserDB
from app.helpers.auth_helpers import (
    is_email,
    is_valid_username,
    get_user_by_email,
    get_user_by_name,
    get_user_by_id,
    store_redis_session,
    revoke_redis_session,
    get_authenticated_user,
)


@pytest.fixture
def session():
    # Setup in-memory SQLite database for testing
    engine = create_engine("sqlite:///:memory:")
    SQLModel.metadata.create_all(engine)
    with Session(engine) as session:
        yield session


@pytest.fixture
def test_user(session):
    user = UserDB(email="test@example.com", password="secret", name="test_user")
    session.add(user)
    session.commit()
    session.refresh(user)
    return user


def test_is_email():
    assert is_email("hello@example.com")
    assert not is_email("hello.example.com")
    assert not is_email("hello@com")
    assert is_email("a.b-c_d@example-domain.org")


def test_is_valid_username():
    assert is_valid_username("User_123")
    assert is_valid_username("user-name")
    assert not is_valid_username("user name")
    assert not is_valid_username("user!name")
    assert not is_valid_username("user$name")


def test_get_user_by_email(session, test_user):
    user = get_user_by_email("test@example.com", session)
    assert user is not None
    assert user.email == "test@example.com"


def test_get_user_by_name(session, test_user):
    user = get_user_by_name("test_user", session)
    assert user is not None
    assert user.name == "test_user"


def test_get_user_by_id(session, test_user):
    user = get_user_by_id(test_user.user_id, session)
    assert user is not None
    assert user.user_id == test_user.user_id


@pytest.mark.asyncio
async def test_store_redis_session(redis_client):
    user = UserDB(user_id=1, name="Alice", role="admin")

    token = await store_redis_session(user, redis_client)

    # Basic token checks
    assert token.access_token
    assert token.refresh_token
    assert token.token_type == "bearer"

    # Check Redis contents
    access_key = f"session:access:{token.access_token}"
    refresh_key = f"session:refresh:{token.refresh_token}"

    access_data = await redis_client.get(access_key)
    refresh_data = await redis_client.get(refresh_key)

    assert access_data is not None
    assert refresh_data is not None

    access_dict = json.loads(access_data)
    refresh_dict = json.loads(refresh_data)

    assert access_dict["id"] == user.user_id
    assert access_dict["name"] == user.name
    assert refresh_dict["user_id"] == user.user_id
    assert refresh_dict["access_token"] == token.access_token


@pytest.mark.asyncio
async def test_revoke_redis_session(redis_client):
    user = UserDB(user_id=2, name="Bob", role="user")
    token = await store_redis_session(user, redis_client)

    # Ensure keys exist before revoke
    assert await redis_client.exists(f"session:access:{token.access_token}")
    assert await redis_client.exists(f"session:refresh:{token.refresh_token}")

    await revoke_redis_session(token.refresh_token, token.access_token, redis_client)

    # Keys should be gone
    assert not await redis_client.exists(f"session:access:{token.access_token}")
    assert not await redis_client.exists(f"session:refresh:{token.refresh_token}")


@pytest.mark.asyncio
async def test_get_authenticated_user_valid(redis_client):
    user = UserDB(user_id=3, name="Charlie", role="user")
    token = await store_redis_session(user, redis_client)

    user_data = await get_authenticated_user(token.access_token, redis_client)
    assert user_data.id == user.user_id
    assert user_data.name == user.name
    assert user_data.role == user.role


@pytest.mark.asyncio
async def test_get_authenticated_user_invalid(redis_client):
    invalid_token = "nonexistenttoken"

    with pytest.raises(HTTPException) as exc_info:
        await get_authenticated_user(token=invalid_token, redis_client=redis_client)

    assert exc_info.value.status_code == status.HTTP_401_UNAUTHORIZED
    assert "Could not validate credentials" in exc_info.value.detail
