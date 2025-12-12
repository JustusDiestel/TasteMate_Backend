import os
from datetime import timedelta

import pytest
import pytest_asyncio
from redis.asyncio import Redis
from sqlalchemy import create_engine, delete
from sqlmodel import SQLModel, Session, select
from starlette.testclient import TestClient
from testcontainers.postgres import PostgresContainer
from testcontainers.redis import RedisContainer

from app.database.models import (
    UserDB,
    UserRole,
    StepDB,
    IngredientDB,
    RecipeDB,
    IngredientNameDB,
    UnitDB,
    RecipeLikeDislikeDB,
    TagDB,
    PictureDB,
    RecipeTagLinkDB,
)
from app.helpers.auth_helpers import UserData


@pytest.fixture(scope="session", autouse=True)
def postgres_container():
    if os.getenv("CI", "false") != "true":
        container = PostgresContainer(
            image="postgres:16-alpine", username="postgres", password="mypassword", dbname="tastemate"
        )
        container.with_bind_ports(5432, 5433)  # container port → host port
        container.start()

        yield container
        container.stop()
    else:
        yield


@pytest.fixture(scope="session", autouse=True)
def redis_container():
    """Start Redis container once per test session."""
    if os.getenv("CI", "false") != "true":
        container = RedisContainer(image="redis:7-alpine", password="password")
        container.with_bind_ports(6379, 6380)  # container port → host port
        container.start()
        yield container
        container.stop()
    else:
        yield


@pytest.fixture(scope="session")
def app():
    # import only after containers are running
    from app.main import app

    return app


@pytest.fixture(scope="session")
def client(app):
    with TestClient(app) as c:
        c.headers.update({"X-API-Key": os.getenv("API_KEY")})
        yield c


@pytest_asyncio.fixture()
async def redis_client():
    url = os.getenv("REDIS_URL")
    client = Redis.from_url(url, password="password")
    yield client
    try:
        await client.aclose()
    except RuntimeError:
        # event loop might already be closed at teardown
        pass


@pytest.fixture(scope="session")
def engine():
    """Create a SQLModel engine connected to the Postgres testcontainer."""
    database_url = os.environ["DATABASE_URL"]
    engine = create_engine(database_url, echo=False)

    return engine


@pytest.fixture
def session(engine):
    """Provide a DB session for each test."""
    with Session(engine) as s:
        SQLModel.metadata.create_all(engine)
        try:
            yield s
        finally:
            # Clean up all recipe-related tables but keep users
            s.exec(delete(RecipeTagLinkDB))
            s.exec(delete(RecipeLikeDislikeDB))
            s.exec(delete(StepDB))
            s.exec(delete(IngredientDB))
            s.exec(delete(TagDB))
            s.exec(delete(PictureDB))
            s.exec(delete(RecipeDB))
            s.exec(delete(IngredientNameDB))
            s.exec(delete(UnitDB))
            s.exec(delete(UserDB))

            s.commit()


@pytest.fixture
def test_user(session):
    """Return an existing test user or create a new one if not present."""
    existing_user = session.scalar(select(UserDB).where(UserDB.email == "test@example.com"))

    if existing_user:
        return existing_user

    user = UserDB(
        email="test@example.com",
        name="testuser",
        password="fakehash",
        role=UserRole.USER,
    )
    session.add(user)

    user_2 = UserDB(
        email="test2@example.com",
        name="testuser2",
        password="fakehash2",
        role=UserRole.USER,
    )
    session.add(user_2)

    session.commit()
    session.refresh(user)
    return user


@pytest.fixture
def admin_user(session):
    """Return an existing test user or create a new one if not present."""
    existing_user = session.scalar(select(UserDB).where(UserDB.email == "test-admin@example.com"))

    if existing_user:
        return existing_user

    user = UserDB(
        email="test-admin@example.com",
        name="testuser.admin",
        password="fakehash",
        role=UserRole.ADMIN,
    )
    session.add(user)
    session.commit()
    session.refresh(user)
    return user


@pytest_asyncio.fixture
async def logged_in_client(session, redis_client, test_user, app):
    """Creates a normal TestClient with a valid Redis auth session."""

    user_data = UserData(id=test_user.user_id, name=test_user.name, role=test_user.role)
    await redis_client.setex(
        "session:access:authtoken123",
        timedelta(minutes=10000),
        user_data.model_dump_json(),
    )

    with TestClient(app) as client:
        client.headers.update({"X-API-Key": os.getenv("API_KEY")})
        client.headers.update({"Authorization": "Bearer authtoken123"})
        yield client


@pytest_asyncio.fixture
async def logged_in_admin_client(session, redis_client, admin_user, app):
    """Creates a normal TestClient with a valid Redis auth session."""

    user_data = UserData(id=admin_user.user_id, name=admin_user.name, role=admin_user.role)
    await redis_client.setex(
        "session:access:authtoken123-admin",
        timedelta(minutes=10000),
        user_data.model_dump_json(),
    )

    with TestClient(app) as client:
        client.headers.update({"X-API-Key": os.getenv("API_KEY")})
        client.headers.update({"Authorization": "Bearer authtoken123-admin"})
        yield client
