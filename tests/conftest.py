import os

import pytest
import pytest_asyncio
from redis.asyncio import Redis
from sqlalchemy import create_engine
from sqlmodel import SQLModel, Session
from starlette.testclient import TestClient
from testcontainers.postgres import PostgresContainer
from testcontainers.redis import RedisContainer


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
        yield c


@pytest_asyncio.fixture(scope="session")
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
        yield s
