import uuid

import pytest
from helpers_api import (
    auth_header,
    create_expense,
    create_group,
    expense_payload,
    join_group,
    make_authed_user,
    setup_group_with_members,
)
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.user import User

# Split math (remainders, rounding, spread invariants) is covered directly in
# test_service_expense.py. These tests cover the HTTP contract: auth, status
# codes, validation, and response shape.


async def post_expense(client: AsyncClient, token: str, group_id: str, payload: dict):
    return await client.post(
        f"/groups/{group_id}/expenses", json=payload, headers=auth_header(token)
    )


def shares_by_user(expense: dict) -> dict[str, int]:
    return {s["user_id"]: s["amount_owed"] for s in expense["shares"]}


# --------------------------------------------------------------------------------------
# Authentication
# --------------------------------------------------------------------------------------


async def test_create_unauthenticated(client: AsyncClient):
    payload = expense_payload(1000, [(str(uuid.uuid7()), 1000)])

    response = await client.post(f"/groups/{uuid.uuid7()}/expenses", json=payload)

    assert response.status_code == 401


async def test_list_unauthenticated(client: AsyncClient):
    response = await client.get(f"/groups/{uuid.uuid7()}/expenses")

    assert response.status_code == 401


# --------------------------------------------------------------------------------------
# Create - happy paths
# --------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("split_type", "raw_values", "expected"),
    [
        ("equal", None, (500, 500)),
        ("exact", (400, 600), (400, 600)),
        ("percentage", (2500, 7500), (250, 750)),
    ],
    ids=["equal", "exact", "percentage"],
)
async def test_create_split_types(
    client: AsyncClient, split_type, raw_values, expected
):
    (a, b), group_id = await setup_group_with_members(client)

    expense = await create_expense(
        client,
        a["token"],
        group_id,
        1000,
        payers=[(a["id"], 1000)],
        participant_ids=[a["id"], b["id"]] if split_type == "equal" else None,
        raw_shares=list(zip((a["id"], b["id"]), raw_values, strict=True))
        if raw_values
        else None,
        split_type=split_type,
    )

    assert expense["split_type"] == split_type
    assert shares_by_user(expense) == {a["id"]: expected[0], b["id"]: expected[1]}


async def test_create_multiple_payers(client: AsyncClient):
    (a, b), group_id = await setup_group_with_members(client)

    expense = await create_expense(
        client,
        a["token"],
        group_id,
        1000,
        payers=[(a["id"], 600), (b["id"], 400)],
        participant_ids=[a["id"], b["id"]],
    )

    payers = {p["user_id"]: p["amount_paid"] for p in expense["payers"]}
    assert payers == {a["id"]: 600, b["id"]: 400}


async def test_create_response_shape(client: AsyncClient):
    (a, b), group_id = await setup_group_with_members(client)

    expense = await create_expense(
        client,
        a["token"],
        group_id,
        1000,
        payers=[(a["id"], 1000)],
        participant_ids=[a["id"], b["id"]],
        description="Dinner",
        currency="EUR",
    )

    assert set(expense) == {
        "id",
        "group_id",
        "description",
        "amount",
        "currency",
        "split_type",
        "created_by",
        "created_at",
        "payers",
        "shares",
    }
    assert expense["group_id"] == group_id
    assert expense["created_by"] == a["id"]
    assert expense["description"] == "Dinner"
    assert expense["currency"] == "EUR"
    assert expense["amount"] == 1000


async def test_any_member_can_create(client: AsyncClient):
    """Not just the admin."""
    (a, b), group_id = await setup_group_with_members(client)

    expense = await create_expense(
        client,
        b["token"],
        group_id,
        1000,
        payers=[(b["id"], 1000)],
        participant_ids=[a["id"], b["id"]],
    )

    assert expense["created_by"] == b["id"]


# --------------------------------------------------------------------------------------
# Create - validation (422)
# --------------------------------------------------------------------------------------


def payer_sum_mismatch(a, b) -> dict:
    return expense_payload(1000, [(a, 999)], participant_ids=[a, b])


def exact_sum_mismatch(a, b) -> dict:
    return expense_payload(
        1000, [(a, 1000)], raw_shares=[(a, 400), (b, 500)], split_type="exact"
    )


def percentage_not_100(a, b) -> dict:
    return expense_payload(
        1000, [(a, 1000)], raw_shares=[(a, 5000), (b, 4000)], split_type="percentage"
    )


def equal_without_participants(a, b) -> dict:
    return expense_payload(1000, [(a, 1000)])


def no_payers(a, b) -> dict:
    return expense_payload(1000, [], participant_ids=[a, b])


def zero_amount(a, b) -> dict:
    return expense_payload(0, [(a, 0)], participant_ids=[a, b])


def invalid_currency(a, b) -> dict:
    return expense_payload(1000, [(a, 1000)], participant_ids=[a, b], currency="SWISS")


def empty_description(a, b) -> dict:
    return expense_payload(1000, [(a, 1000)], participant_ids=[a, b], description="")


def unknown_split_type(a, b) -> dict:
    return expense_payload(
        1000, [(a, 1000)], participant_ids=[a, b], split_type="vibes"
    )


def negative_exact_share(a, b) -> dict:
    return expense_payload(
        1000, [(a, 1000)], raw_shares=[(a, 1200), (b, -200)], split_type="exact"
    )


def negative_percentage(a, b) -> dict:
    return expense_payload(
        1000, [(a, 1000)], raw_shares=[(a, 12000), (b, -2000)], split_type="percentage"
    )


def duplicate_participant(a, b) -> dict:
    return expense_payload(1000, [(a, 1000)], participant_ids=[a, a])


def duplicate_payer(a, b) -> dict:
    return expense_payload(1000, [(a, 500), (a, 500)], participant_ids=[a, b])


@pytest.mark.parametrize(
    "build_payload",
    [
        payer_sum_mismatch,
        exact_sum_mismatch,
        percentage_not_100,
        equal_without_participants,
        no_payers,
        zero_amount,
        invalid_currency,
        empty_description,
        unknown_split_type,
        negative_exact_share,
        negative_percentage,
        duplicate_participant,
        duplicate_payer,
    ],
    ids=lambda f: f.__name__,
)
async def test_create_invalid_payload(client: AsyncClient, build_payload):
    (a, b), group_id = await setup_group_with_members(client)

    response = await post_expense(
        client, a["token"], group_id, build_payload(a["id"], b["id"])
    )

    assert response.status_code == 422


# --------------------------------------------------------------------------------------
# Create - authorization
# --------------------------------------------------------------------------------------


async def test_create_non_member_gets_404(client: AsyncClient):
    """Same response as a nonexistent group, so existence isn't leaked."""
    (a, _), group_id = await setup_group_with_members(client)
    outsider = await make_authed_user(client, "z")

    response = await post_expense(
        client,
        outsider["token"],
        group_id,
        expense_payload(1000, [(a["id"], 1000)], participant_ids=[a["id"]]),
    )

    assert response.status_code == 404


async def test_create_nonexistent_group_gets_404(client: AsyncClient):
    a = await make_authed_user(client, "a")

    response = await post_expense(
        client,
        a["token"],
        str(uuid.uuid7()),
        expense_payload(1000, [(a["id"], 1000)], participant_ids=[a["id"]]),
    )

    assert response.status_code == 404


@pytest.mark.parametrize("role", ["payer", "participant"])
async def test_create_with_non_member_involved_gets_422(client: AsyncClient, role):
    """The caller is a member, but names someone who isn't."""
    (a, _), group_id = await setup_group_with_members(client)
    outsider = await make_authed_user(client, "z")

    if role == "payer":
        payload = expense_payload(
            1000, [(outsider["id"], 1000)], participant_ids=[a["id"]]
        )
    else:
        payload = expense_payload(
            1000, [(a["id"], 1000)], participant_ids=[a["id"], outsider["id"]]
        )

    response = await post_expense(client, a["token"], group_id, payload)

    assert response.status_code == 422


@pytest.mark.parametrize("role", ["payer", "participant"])
async def test_create_with_inactive_member_gets_422(
    client: AsyncClient, db_session: AsyncSession, role
):
    """Inactive users stay group members, but can't log in to see or dispute a
    debt, so they can't be put on new expenses."""
    (a, b), group_id = await setup_group_with_members(client)

    db_user = await db_session.get(User, uuid.UUID(b["id"]))
    assert db_user is not None
    db_user.is_active = False
    await db_session.flush()

    if role == "payer":
        payload = expense_payload(1000, [(b["id"], 1000)], participant_ids=[a["id"]])
    else:
        payload = expense_payload(
            1000, [(a["id"], 1000)], participant_ids=[a["id"], b["id"]]
        )

    response = await post_expense(client, a["token"], group_id, payload)

    assert response.status_code == 422


# --------------------------------------------------------------------------------------
# List
# --------------------------------------------------------------------------------------


async def test_list_returns_group_expenses(client: AsyncClient):
    (a, b), group_id = await setup_group_with_members(client)
    participants = [a["id"], b["id"]]

    first = await create_expense(
        client, a["token"], group_id, 1000, [(a["id"], 1000)], participants
    )
    second = await create_expense(
        client, b["token"], group_id, 400, [(b["id"], 400)], participants
    )

    response = await client.get(
        f"/groups/{group_id}/expenses", headers=auth_header(b["token"])
    )

    assert response.status_code == 200
    assert {e["id"] for e in response.json()} == {first["id"], second["id"]}


async def test_list_excludes_other_groups(client: AsyncClient):
    (a, b), group_id = await setup_group_with_members(client)
    other = await create_group(client, a["token"], "Other")
    await join_group(client, b["token"], other["invite_token"])
    participants = [a["id"], b["id"]]

    mine = await create_expense(
        client, a["token"], group_id, 1000, [(a["id"], 1000)], participants
    )
    await create_expense(
        client, a["token"], other["id"], 500, [(a["id"], 500)], participants
    )

    response = await client.get(
        f"/groups/{group_id}/expenses", headers=auth_header(a["token"])
    )

    assert [e["id"] for e in response.json()] == [mine["id"]]


async def test_list_empty_group(client: AsyncClient):
    (a, _), group_id = await setup_group_with_members(client)

    response = await client.get(
        f"/groups/{group_id}/expenses", headers=auth_header(a["token"])
    )

    assert response.status_code == 200
    assert response.json() == []


async def test_list_non_member_gets_404(client: AsyncClient):
    _, group_id = await setup_group_with_members(client)
    outsider = await make_authed_user(client, "z")

    response = await client.get(
        f"/groups/{group_id}/expenses", headers=auth_header(outsider["token"])
    )

    assert response.status_code == 404


async def test_list_nonexistent_group_gets_404(client: AsyncClient):
    a = await make_authed_user(client, "a")

    response = await client.get(
        f"/groups/{uuid.uuid7()}/expenses", headers=auth_header(a["token"])
    )

    assert response.status_code == 404


async def test_list_loads_payers_and_shares_in_fresh_session(
    client: AsyncClient, db_session: AsyncSession
):
    """In production each request gets a fresh session, so the list query must
    eager-load payers/shares itself. The shared test session would otherwise
    mask a missing selectinload, since create() already loaded those
    relationships into the identity map. expire_all() simulates a fresh
    session."""
    (a, b), group_id = await setup_group_with_members(client)
    await create_expense(
        client, a["token"], group_id, 1000, [(a["id"], 1000)], [a["id"], b["id"]]
    )

    db_session.expire_all()

    response = await client.get(
        f"/groups/{group_id}/expenses", headers=auth_header(a["token"])
    )

    assert response.status_code == 200
    expense = response.json()[0]
    assert len(expense["payers"]) == 1
    assert shares_by_user(expense) == {a["id"]: 500, b["id"]: 500}


# --------------------------------------------------------------------------------------
# Delete
# --------------------------------------------------------------------------------------


async def delete_expense(client: AsyncClient, token: str, group_id: str, expense_id):
    return await client.delete(
        f"/groups/{group_id}/expenses/{expense_id}", headers=auth_header(token)
    )


async def test_creator_can_delete_expense(client: AsyncClient):
    (a, b), group_id = await setup_group_with_members(client)
    expense = await create_expense(
        client, b["token"], group_id, 1000, [(b["id"], 1000)], [a["id"], b["id"]]
    )

    response = await delete_expense(client, b["token"], group_id, expense["id"])
    listing = await client.get(
        f"/groups/{group_id}/expenses", headers=auth_header(b["token"])
    )

    assert response.status_code == 204
    assert listing.json() == []


async def test_admin_can_delete_someone_elses_expense(client: AsyncClient):
    (admin, b), group_id = await setup_group_with_members(client)
    expense = await create_expense(
        client, b["token"], group_id, 1000, [(b["id"], 1000)], [admin["id"], b["id"]]
    )

    response = await delete_expense(client, admin["token"], group_id, expense["id"])

    assert response.status_code == 204


async def test_other_member_cannot_delete_expense(client: AsyncClient):
    (a, b, c), group_id = await setup_group_with_members(client, size=3)
    expense = await create_expense(
        client, b["token"], group_id, 1000, [(b["id"], 1000)], [a["id"], b["id"]]
    )

    response = await delete_expense(client, c["token"], group_id, expense["id"])

    assert response.status_code == 403


async def test_deleting_expense_removes_it_from_balances(client: AsyncClient):
    """Payers and shares go with the expense, so a group with no other
    activity has no balances left at all."""
    (a, b), group_id = await setup_group_with_members(client)
    expense = await create_expense(
        client, a["token"], group_id, 1000, [(a["id"], 1000)], [a["id"], b["id"]]
    )

    await delete_expense(client, a["token"], group_id, expense["id"])
    balances = await client.get(
        f"/groups/{group_id}/balances", headers=auth_header(a["token"])
    )

    assert balances.json() == []


async def test_delete_expense_from_another_group_gets_404(client: AsyncClient):
    """IDs are scoped to the group in the URL, even for a member of both."""
    (a, _), group_id = await setup_group_with_members(client)
    other = await create_group(client, a["token"], "Other")
    foreign = await create_expense(
        client, a["token"], other["id"], 1000, [(a["id"], 1000)], [a["id"]]
    )

    response = await delete_expense(client, a["token"], group_id, foreign["id"])

    assert response.status_code == 404


async def test_delete_nonexistent_expense_gets_404(client: AsyncClient):
    (a, _), group_id = await setup_group_with_members(client)

    response = await delete_expense(client, a["token"], group_id, uuid.uuid7())

    assert response.status_code == 404


async def test_delete_expense_as_non_member_gets_404(client: AsyncClient):
    (a, b), group_id = await setup_group_with_members(client)
    expense = await create_expense(
        client, a["token"], group_id, 1000, [(a["id"], 1000)], [a["id"], b["id"]]
    )
    outsider = await make_authed_user(client, "z")

    response = await delete_expense(client, outsider["token"], group_id, expense["id"])

    assert response.status_code == 404


async def test_delete_expense_unauthenticated(client: AsyncClient):
    response = await client.delete(f"/groups/{uuid.uuid7()}/expenses/{uuid.uuid7()}")

    assert response.status_code == 401
