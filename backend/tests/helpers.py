from httpx import AsyncClient


async def register(client: AsyncClient, username: str, email: str, password: str):
    response = await client.post(
        "/auth/register",
        json={
            "username": username,
            "email": email,
            "password": password,
        },
    )
    assert response.status_code == 201, response.json()
    return response.json()


async def login(client: AsyncClient, identifier: str, password: str):
    response = await client.post(
        "/auth/login",
        json={"identifier": identifier, "password": password},
    )
    assert response.status_code == 200, response.json()
    return response.json()
