import pytest
from asgi_lifespan import LifespanManager
from httpx import AsyncClient
from redis.exceptions import ConnectionError

from app.main import app  # your FastAPI app

pytestmark = pytest.mark.asyncio


async def test_redis_connection():
    """Ensure Redis is available and responds to ping."""
    async with LifespanManager(app):
        async with AsyncClient(base_url="http://test", transport=None):
            redis = app.state.redis
            assert redis is not None, "Redis client was not initialized"

            try:
                pong = await redis.ping()
            except ConnectionError:
                pytest.fail("Redis is not reachable")

            assert pong is True


async def test_redis_set_get():
    """Check that set/get roundtrip works."""
    async with LifespanManager(app):
        async with AsyncClient(base_url="http://test", transport=None):
            redis = app.state.redis

            key = "test:key"
            value = "hello"

            await redis.set(key, value)
            res = await redis.get(key)

            assert res == value

            await redis.delete(key)
