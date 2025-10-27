import httpx
import pytest

from app.main import app


@pytest.mark.asyncio
async def test_app_starts():
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as ac:
        response = await ac.get("/docs")
    assert response.status_code in (200, 404)
