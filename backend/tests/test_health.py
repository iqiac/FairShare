from httpx import AsyncClient


async def test_health_returns_ok(client: AsyncClient):
    response = await client.get("/health")
    assert response.status_code == 200

    data = response.json()
    assert data["status"] == "ok"
    assert data["db"] == "connected"


async def test_health_has_env(client: AsyncClient):
    response = await client.get("/health")
    assert "env" in response.json()
