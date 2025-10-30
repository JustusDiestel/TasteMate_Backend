import pytest
from starlette import status


@pytest.mark.asyncio
async def test_monitor_endpoint(logged_in_admin_client):
    """Ensure /monitor returns correct structure and statuses."""
    response = logged_in_admin_client.get("/admin/monitor")

    # --- Basic checks ---
    assert response.status_code == status.HTTP_200_OK
    data = response.json()

    # --- Structural validation ---
    assert set(data.keys()) == {"cpu", "memory", "redis", "database"}

    # --- CPU ---
    assert "usage_percent" in data["cpu"]
    assert isinstance(data["cpu"]["usage_percent"], (int, float))

    # --- Memory ---
    mem = data["memory"]
    assert all(k in mem for k in ("total_mb", "used_mb", "percent"))
    assert mem["total_mb"] > 0
    assert 0 <= mem["percent"] <= 100

    # --- Redis & DB ---
    redis_status = data["redis"]["status"]
    db_status = data["database"]["status"]
    assert redis_status in ("online", "offline")
    assert db_status in ("online", "offline")

    # --- Optional debug info ---
    print("Monitor data:", data)
