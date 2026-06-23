from httpx import AsyncClient

# --------------------------------------------------------------------------------------
# Auth
# --------------------------------------------------------------------------------------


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


# --------------------------------------------------------------------------------------
# Groups
# --------------------------------------------------------------------------------------


async def create_group(client: AsyncClient, token: str, name: str) -> dict:
    response = await client.post(
        "/groups",
        json={"name": name},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 201, response.json()
    return response.json()


async def join_group(client: AsyncClient, token: str, invite_token: str) -> dict:
    response = await client.post(
        f"/groups/join/{invite_token}",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 201, response.json()
    return response.json()
