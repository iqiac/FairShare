import uuid

import pytest
from helpers import create_group, join_group, login, register
from httpx import AsyncClient


@pytest.fixture
def group_name() -> str:
    return "Test group"


@pytest.fixture
async def auth_client(client: AsyncClient) -> tuple[AsyncClient, dict]:
    """A registered and logged-in user with their token."""
    user = await register(
        client,
        "user",
        "user@example.com",
        "password",
    )
    token_data = await login(client, user["email"], "password")
    return client, token_data


@pytest.fixture
async def other_auth_client(client: AsyncClient) -> tuple[AsyncClient, dict]:
    """A second registered and logged-in user with their token."""
    user = await register(
        client,
        "other-user",
        "other-user@example.com",
        "password",
    )
    token_data = await login(client, user["email"], "password")
    return client, token_data


# --------------------------------------------------------------------------------------
# Creation
# --------------------------------------------------------------------------------------


async def test_create_group_success(auth_client, group_name):
    client, token_data = auth_client
    response = await create_group(client, token_data["access_token"], group_name)

    assert response["name"] == group_name
    assert "id" in response
    assert "invite_token" in response
    assert "admin_id" in response


async def test_group_unauthenticated(client: AsyncClient, group_name):
    response = await client.post("/groups", json={"name": group_name})

    assert response.status_code == 401


@pytest.mark.parametrize(
    "payload",
    [
        {},  # Missing name
        {"name": ""},  # Empty name
        {"name": "x" * 51},  # Name too long
    ],
)
async def test_create_group_invalid_payload(auth_client, payload):
    client, token_data = auth_client
    response = await client.post(
        "/groups",
        json=payload,
        headers={"Authorization": f"Bearer {token_data['access_token']}"},
    )

    assert response.status_code == 422


async def test_create_group_creator_is_member(auth_client, group_name):
    client, token_data = auth_client
    group = await create_group(client, token_data["access_token"], group_name)

    response = await client.get(
        f"/groups/{group['id']}",
        headers={"Authorization": f"Bearer {token_data['access_token']}"},
    )

    assert response.status_code == 200
    member_ids = [m["user_id"] for m in response.json()["members"]]
    assert group["admin_id"] in member_ids


# --------------------------------------------------------------------------------------
# Listing groups
# --------------------------------------------------------------------------------------


async def test_list_groups_empty(auth_client):
    client, token_data = auth_client
    response = await client.get(
        "/groups",
        headers={"Authorization": f"Bearer {token_data['access_token']}"},
    )

    assert response.status_code == 200
    assert response.json() == []


async def test_list_groups_returns_own_groups(auth_client, group_name):
    client, token_data = auth_client
    await create_group(client, token_data["access_token"], group_name)

    response = await client.get(
        "/groups",
        headers={"Authorization": f"Bearer {token_data['access_token']}"},
    )

    assert response.status_code == 200
    assert len(response.json()) == 1
    assert response.json()[0]["name"] == group_name


async def test_list_groups_unauthenticated(client: AsyncClient):
    response = await client.get("/groups")

    assert response.status_code == 401


# --------------------------------------------------------------------------------------
# Get group details
# --------------------------------------------------------------------------------------


async def test_get_group_success(auth_client, group_name):
    client, token_data = auth_client
    group = await create_group(client, token_data["access_token"], group_name)

    response = await client.get(
        f"/groups/{group['id']}",
        headers={"Authorization": f"Bearer {token_data['access_token']}"},
    )

    assert response.status_code == 200
    data = response.json()
    assert data["id"] == group["id"]
    assert data["name"] == group_name
    assert "members" in data
    assert len(data["members"]) == 1


async def test_get_group_not_found(auth_client):
    client, token_data = auth_client

    response = await client.get(
        f"/groups/{uuid.uuid7()}",
        headers={"Authorization": f"Bearer {token_data['access_token']}"},
    )

    assert response.status_code == 404


async def test_get_group_not_member(auth_client, other_auth_client, group_name):
    client, token_data = auth_client
    _, other_token_data = other_auth_client
    group = await create_group(client, token_data["access_token"], group_name)

    response = await client.get(
        f"/groups/{group['id']}",
        headers={"Authorization": f"Bearer {other_token_data['access_token']}"},
    )

    assert response.status_code == 404


# --------------------------------------------------------------------------------------
# Regenerate invite token
# --------------------------------------------------------------------------------------


async def test_regenerate_invite_token_success(auth_client, group_name):
    client, token_data = auth_client
    group = await create_group(client, token_data["access_token"], group_name)
    old_token = group["invite_token"]

    response = await client.post(
        f"/groups/{group['id']}/invite/regenerate",
        headers={"Authorization": f"Bearer {token_data['access_token']}"},
    )

    assert response.status_code == 200
    data = response.json()
    assert data["invite_token"] != old_token
    assert data["id"] == group["id"]
    assert data["name"] == group["name"]


async def test_regenerate_invite_token_non_admin(
    auth_client, other_auth_client, group_name
):
    client, token_data = auth_client
    _, other_token_data = other_auth_client
    group = await create_group(client, token_data["access_token"], group_name)
    await join_group(client, other_token_data["access_token"], group["invite_token"])

    response = await client.post(
        f"/groups/{group['id']}/invite/regenerate",
        headers={"Authorization": f"Bearer {other_token_data['access_token']}"},
    )

    assert response.status_code == 403


async def test_regenerate_invite_token_non_member(
    auth_client, other_auth_client, group_name
):
    client, token_data = auth_client
    _, other_token_data = other_auth_client
    group = await create_group(client, token_data["access_token"], group_name)

    response = await client.post(
        f"/groups/{group['id']}/invite/regenerate",
        headers={"Authorization": f"Bearer {other_token_data['access_token']}"},
    )

    assert response.status_code == 403


async def test_regenerate_old_token_invalid(auth_client, other_auth_client, group_name):
    client, token_data = auth_client
    _, other_token_data = other_auth_client
    group = await create_group(client, token_data["access_token"], group_name)
    old_token = group["invite_token"]

    await client.post(
        f"/groups/{group['id']}/invite/regenerate",
        headers={"Authorization": f"Bearer {token_data['access_token']}"},
    )

    response = await client.post(
        f"/groups/join/{old_token}",
        headers={"Authorization": f"Bearer {other_token_data['access_token']}"},
    )
    assert response.status_code == 404


async def test_regenerate_new_token_works(auth_client, other_auth_client, group_name):
    client, token_data = auth_client
    _, other_token_data = other_auth_client
    group = await create_group(client, token_data["access_token"], group_name)

    response = await client.post(
        f"/groups/{group['id']}/invite/regenerate",
        headers={"Authorization": f"Bearer {token_data['access_token']}"},
    )

    new_token = response.json()["invite_token"]
    response = await client.post(
        f"/groups/join/{new_token}",
        headers={"Authorization": f"Bearer {other_token_data['access_token']}"},
    )
    assert response.status_code == 201


# --------------------------------------------------------------------------------------
# Join group
# --------------------------------------------------------------------------------------


async def test_join_group_success(auth_client, other_auth_client, group_name):
    client, token_data = auth_client
    _, other_token_data = other_auth_client
    group = await create_group(client, token_data["access_token"], group_name)

    response = await join_group(
        client,
        other_token_data["access_token"],
        group["invite_token"],
    )

    assert response["id"] == group["id"]


async def test_join_group_member_count_increases(
    auth_client, other_auth_client, group_name
):
    client, token_data = auth_client
    _, other_token_data = other_auth_client
    group = await create_group(client, token_data["access_token"], group_name)

    await join_group(client, other_token_data["access_token"], group["invite_token"])

    response = await client.get(
        f"/groups/{group['id']}",
        headers={"Authorization": f"Bearer {token_data['access_token']}"},
    )
    assert len(response.json()["members"]) == 2


async def test_join_group_invalid_token(auth_client):
    client, token_data = auth_client

    response = await client.post(
        f"/groups/join/{uuid.uuid7()}",
        headers={"Authorization": f"Bearer {token_data['access_token']}"},
    )

    assert response.status_code == 404


async def test_join_group_already_member(auth_client, group_name):
    client, token_data = auth_client
    group = await create_group(client, token_data["access_token"], group_name)

    response = await client.post(
        f"/groups/join/{group['invite_token']}",
        headers={"Authorization": f"Bearer {token_data['access_token']}"},
    )

    assert response.status_code == 409


async def test_join_group_unauthenticated(auth_client, group_name):
    client, token_data = auth_client
    group = await create_group(client, token_data["access_token"], group_name)

    response = await client.post(f"/groups/join/{group['invite_token']}")

    assert response.status_code == 401


# --------------------------------------------------------------------------------------
# Deletion
# --------------------------------------------------------------------------------------


async def test_delete_group_success(auth_client, group_name):
    client, token_data = auth_client
    group = await create_group(client, token_data["access_token"], group_name)

    response = await client.delete(
        f"/groups/{group['id']}",
        headers={"Authorization": f"Bearer {token_data['access_token']}"},
    )

    assert response.status_code == 204


async def test_delete_group_not_admin(auth_client, other_auth_client, group_name):
    client, token_data = auth_client
    _, other_token_data = other_auth_client
    group = await create_group(client, token_data["access_token"], group_name)
    await join_group(client, other_token_data["access_token"], group["invite_token"])

    response = await client.delete(
        f"/groups/{group['id']}",
        headers={"Authorization": f"Bearer {other_token_data['access_token']}"},
    )

    assert response.status_code == 403


async def test_delete_group_not_found(auth_client):
    client, token_data = auth_client

    response = await client.delete(
        f"/groups/{uuid.uuid7()}",
        headers={"Authorization": f"Bearer {token_data['access_token']}"},
    )

    assert response.status_code == 404


async def test_delete_group_removes_members(auth_client, other_auth_client, group_name):
    client, token_data = auth_client
    _, other_token_data = other_auth_client
    group = await create_group(client, token_data["access_token"], group_name)
    await join_group(client, other_token_data["access_token"], group["invite_token"])

    await client.delete(
        f"/groups/{group['id']}",
        headers={"Authorization": f"Bearer {token_data['access_token']}"},
    )

    response = await client.get(
        "/groups",
        headers={"Authorization": f"Bearer {other_token_data['access_token']}"},
    )
    assert response.json() == []


async def test_delete_group_unauthenticated(auth_client, group_name):
    client, token_data = auth_client
    group = await create_group(client, token_data["access_token"], group_name)

    response = await client.delete(f"/groups/{group['id']}")

    assert response.status_code == 401
