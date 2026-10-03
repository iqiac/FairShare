import uuid

import pytest
from helpers_api import (
    auth_header,
    create_expense,
    create_group,
    join_group,
    make_authed_user,
    setup_group_with_members,
)
from httpx import AsyncClient


@pytest.fixture
def group_name() -> str:
    return "Test group"


@pytest.fixture
async def admin_token(client: AsyncClient) -> str:
    """Registered, logged-in user. Admin of any group created with this token."""
    member = await make_authed_user(client, "admin")
    return member["token"]


@pytest.fixture
async def other_token(client: AsyncClient) -> str:
    """A second registered, logged-in user - not a member of anything yet."""
    member = await make_authed_user(client, "other")
    return member["token"]


# --------------------------------------------------------------------------------------
# Creation
# --------------------------------------------------------------------------------------


async def test_create_group_success(client: AsyncClient, admin_token, group_name):
    response = await create_group(client, admin_token, group_name)

    assert response["name"] == group_name
    assert "id" in response
    assert "invite_token" in response
    assert "admin_id" in response


async def test_create_group_unauthenticated(client: AsyncClient, group_name):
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
async def test_create_group_invalid_payload(client: AsyncClient, admin_token, payload):
    response = await client.post(
        "/groups", json=payload, headers=auth_header(admin_token)
    )

    assert response.status_code == 422


async def test_create_group_creator_is_member(
    client: AsyncClient, admin_token, group_name
):
    group = await create_group(client, admin_token, group_name)

    response = await client.get(
        f"/groups/{group['id']}", headers=auth_header(admin_token)
    )

    assert response.status_code == 200
    member_ids = [m["user_id"] for m in response.json()["members"]]
    assert group["admin_id"] in member_ids


# --------------------------------------------------------------------------------------
# Listing groups
# --------------------------------------------------------------------------------------


async def test_list_groups_empty(client: AsyncClient, admin_token):
    response = await client.get("/groups", headers=auth_header(admin_token))

    assert response.status_code == 200
    assert response.json() == []


async def test_list_groups_returns_own_groups(
    client: AsyncClient, admin_token, group_name
):
    await create_group(client, admin_token, group_name)

    response = await client.get("/groups", headers=auth_header(admin_token))

    assert response.status_code == 200
    assert len(response.json()) == 1
    assert response.json()[0]["name"] == group_name


async def test_list_groups_unauthenticated(client: AsyncClient):
    response = await client.get("/groups")

    assert response.status_code == 401


# --------------------------------------------------------------------------------------
# Get group details
# --------------------------------------------------------------------------------------


async def test_get_group_success(client: AsyncClient, admin_token, group_name):
    group = await create_group(client, admin_token, group_name)

    response = await client.get(
        f"/groups/{group['id']}", headers=auth_header(admin_token)
    )

    assert response.status_code == 200
    data = response.json()
    assert data["id"] == group["id"]
    assert data["name"] == group_name
    assert "members" in data
    assert len(data["members"]) == 1


async def test_get_group_not_found(client: AsyncClient, admin_token):
    response = await client.get(
        f"/groups/{uuid.uuid7()}", headers=auth_header(admin_token)
    )

    assert response.status_code == 404


async def test_get_group_not_member(
    client: AsyncClient, admin_token, other_token, group_name
):
    group = await create_group(client, admin_token, group_name)

    response = await client.get(
        f"/groups/{group['id']}", headers=auth_header(other_token)
    )

    assert response.status_code == 404


# --------------------------------------------------------------------------------------
# Regenerate invite token
# --------------------------------------------------------------------------------------


async def test_regenerate_invite_token_success(
    client: AsyncClient, admin_token, group_name
):
    group = await create_group(client, admin_token, group_name)
    old_token = group["invite_token"]

    response = await client.post(
        f"/groups/{group['id']}/invite/regenerate", headers=auth_header(admin_token)
    )

    assert response.status_code == 200
    data = response.json()
    assert data["invite_token"] != old_token
    assert data["id"] == group["id"]
    assert data["name"] == group["name"]


async def test_regenerate_invite_token_non_admin(
    client: AsyncClient, admin_token, other_token, group_name
):
    group = await create_group(client, admin_token, group_name)
    await join_group(client, other_token, group["invite_token"])

    response = await client.post(
        f"/groups/{group['id']}/invite/regenerate", headers=auth_header(other_token)
    )

    assert response.status_code == 403


async def test_regenerate_invite_token_non_member(
    client: AsyncClient, admin_token, other_token, group_name
):
    group = await create_group(client, admin_token, group_name)

    response = await client.post(
        f"/groups/{group['id']}/invite/regenerate", headers=auth_header(other_token)
    )

    assert response.status_code == 404


async def test_regenerate_old_token_invalid(
    client: AsyncClient, admin_token, other_token, group_name
):
    group = await create_group(client, admin_token, group_name)
    old_token = group["invite_token"]

    await client.post(
        f"/groups/{group['id']}/invite/regenerate", headers=auth_header(admin_token)
    )

    response = await client.post(
        f"/groups/join/{old_token}", headers=auth_header(other_token)
    )

    assert response.status_code == 404


async def test_regenerate_new_token_works(
    client: AsyncClient, admin_token, other_token, group_name
):
    group = await create_group(client, admin_token, group_name)

    response = await client.post(
        f"/groups/{group['id']}/invite/regenerate", headers=auth_header(admin_token)
    )
    new_token = response.json()["invite_token"]

    response = await client.post(
        f"/groups/join/{new_token}", headers=auth_header(other_token)
    )

    assert response.status_code == 201


# --------------------------------------------------------------------------------------
# Join group
# --------------------------------------------------------------------------------------


async def test_join_group_success(
    client: AsyncClient, admin_token, other_token, group_name
):
    group = await create_group(client, admin_token, group_name)

    response = await join_group(client, other_token, group["invite_token"])

    assert response["id"] == group["id"]


async def test_join_group_member_count_increases(
    client: AsyncClient, admin_token, other_token, group_name
):
    group = await create_group(client, admin_token, group_name)
    await join_group(client, other_token, group["invite_token"])

    response = await client.get(
        f"/groups/{group['id']}", headers=auth_header(admin_token)
    )

    assert len(response.json()["members"]) == 2


async def test_join_group_invalid_token(client: AsyncClient, admin_token):
    response = await client.post(
        f"/groups/join/{uuid.uuid7()}", headers=auth_header(admin_token)
    )

    assert response.status_code == 404


async def test_join_group_already_member(client: AsyncClient, admin_token, group_name):
    group = await create_group(client, admin_token, group_name)

    response = await client.post(
        f"/groups/join/{group['invite_token']}", headers=auth_header(admin_token)
    )

    assert response.status_code == 409


async def test_join_group_unauthenticated(client: AsyncClient, admin_token, group_name):
    group = await create_group(client, admin_token, group_name)

    response = await client.post(f"/groups/join/{group['invite_token']}")

    assert response.status_code == 401


# --------------------------------------------------------------------------------------
# Deletion
# --------------------------------------------------------------------------------------


async def test_delete_group_success(client: AsyncClient, admin_token, group_name):
    group = await create_group(client, admin_token, group_name)

    response = await client.delete(
        f"/groups/{group['id']}", headers=auth_header(admin_token)
    )

    assert response.status_code == 204


async def test_delete_group_non_admin(
    client: AsyncClient, admin_token, other_token, group_name
):
    group = await create_group(client, admin_token, group_name)
    await join_group(client, other_token, group["invite_token"])

    response = await client.delete(
        f"/groups/{group['id']}", headers=auth_header(other_token)
    )

    assert response.status_code == 403


async def test_delete_group_non_member(
    client: AsyncClient, admin_token, other_token, group_name
):
    group = await create_group(client, admin_token, group_name)

    response = await client.delete(
        f"/groups/{group['id']}", headers=auth_header(other_token)
    )

    assert response.status_code == 404


async def test_delete_group_not_found(client: AsyncClient, admin_token):
    response = await client.delete(
        f"/groups/{uuid.uuid7()}", headers=auth_header(admin_token)
    )

    assert response.status_code == 404


async def test_delete_group_disappears_from_other_members_list(
    client: AsyncClient, admin_token, other_token, group_name
):
    group = await create_group(client, admin_token, group_name)
    await join_group(client, other_token, group["invite_token"])

    await client.delete(f"/groups/{group['id']}", headers=auth_header(admin_token))

    response = await client.get("/groups", headers=auth_header(other_token))

    assert response.json() == []


async def test_delete_group_unauthenticated(
    client: AsyncClient, admin_token, group_name
):
    group = await create_group(client, admin_token, group_name)

    response = await client.delete(f"/groups/{group['id']}")

    assert response.status_code == 401


# --------------------------------------------------------------------------------------
# Deletion with expenses
# --------------------------------------------------------------------------------------


async def test_delete_group_with_unsettled_balances_returns_409(client: AsyncClient):
    """Admin fronts the whole bill, so the other member owes 500."""
    (admin, other), group_id = await setup_group_with_members(client)
    await create_expense(
        client,
        admin["token"],
        group_id,
        1000,
        [(admin["id"], 1000)],
        [admin["id"], other["id"]],
    )

    response = await client.delete(
        f"/groups/{group_id}", headers=auth_header(admin["token"])
    )

    assert response.status_code == 409


async def test_delete_group_with_settled_balances_succeeds(client: AsyncClient):
    """Each member fronts their own share, so nothing is owed and the
    expense history is allowed to go with the group."""
    (admin, other), group_id = await setup_group_with_members(client)
    await create_expense(
        client,
        admin["token"],
        group_id,
        1000,
        [(admin["id"], 500), (other["id"], 500)],
        [admin["id"], other["id"]],
    )

    response = await client.delete(
        f"/groups/{group_id}", headers=auth_header(admin["token"])
    )
    after = await client.get(f"/groups/{group_id}", headers=auth_header(admin["token"]))

    assert response.status_code == 204
    assert after.status_code == 404


async def test_delete_group_blocked_by_any_unsettled_currency(client: AsyncClient):
    """Settled in CHF, still open in USD. One unsettled currency is enough to
    block deletion - guards against the check ever being narrowed to a single
    currency."""
    (admin, other), group_id = await setup_group_with_members(client)
    participants = [admin["id"], other["id"]]

    await create_expense(
        client,
        admin["token"],
        group_id,
        1000,
        [(admin["id"], 500), (other["id"], 500)],
        participants,
        currency="CHF",
    )
    await create_expense(
        client,
        admin["token"],
        group_id,
        1000,
        [(admin["id"], 1000)],
        participants,
        currency="USD",
    )

    response = await client.delete(
        f"/groups/{group_id}", headers=auth_header(admin["token"])
    )

    assert response.status_code == 409
