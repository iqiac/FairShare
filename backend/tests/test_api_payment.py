import uuid

import pytest
from helpers_api import (
    auth_header,
    create_expense,
    create_group,
    create_payment,
    join_group,
    make_authed_user,
    setup_group_with_members,
)
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.user import User


async def post_payment(client: AsyncClient, token: str, group_id: str, body: dict):
    return await client.post(
        f"/groups/{group_id}/payments", json=body, headers=auth_header(token)
    )


def payment_body(from_user: str, to_user: str, amount=1000, currency="CHF") -> dict:
    return {
        "from_user": from_user,
        "to_user": to_user,
        "amount": amount,
        "currency": currency,
    }


async def get_entry(
    client: AsyncClient, token: str, group_id: str, endpoint: str, currency="CHF"
) -> dict:
    """One currency's entry from a balance endpoint."""
    response = await client.get(
        f"/groups/{group_id}/{endpoint}", headers=auth_header(token)
    )
    assert response.status_code == 200, response.json()
    entry = next((e for e in response.json() if e["currency"] == currency), None)
    assert entry is not None, f"no {currency} entry in /{endpoint}"
    return entry


def balances_by_user(entry: dict) -> dict[str, int]:
    return {b["user_id"]: b["amount"] for b in entry["balances"]}


# --------------------------------------------------------------------------------------
# Authentication and authorization
# --------------------------------------------------------------------------------------


@pytest.mark.parametrize("method", ["get", "post"])
async def test_requires_authentication(client: AsyncClient, method):
    body = payment_body(str(uuid.uuid7()), str(uuid.uuid7()))

    response = await client.request(
        method, f"/groups/{uuid.uuid7()}/payments", json=body
    )

    assert response.status_code == 401


@pytest.mark.parametrize("method", ["get", "post"])
async def test_non_member_gets_404(client: AsyncClient, method):
    (a, b), group_id = await setup_group_with_members(client)
    outsider = await make_authed_user(client, "z")

    response = await client.request(
        method,
        f"/groups/{group_id}/payments",
        json=payment_body(a["id"], b["id"]),
        headers=auth_header(outsider["token"]),
    )

    assert response.status_code == 404


# --------------------------------------------------------------------------------------
# Create
# --------------------------------------------------------------------------------------


async def test_create_payment(client: AsyncClient):
    (a, b), group_id = await setup_group_with_members(client)

    payment = await create_payment(client, b["token"], group_id, b["id"], a["id"], 500)

    assert payment["from_user"] == b["id"]
    assert payment["to_user"] == a["id"]
    assert payment["amount"] == 500
    assert payment["currency"] == "CHF"
    assert payment["created_by"] == b["id"]
    assert payment["group_id"] == group_id


async def test_any_member_can_record_a_payment_between_others(client: AsyncClient):
    (a, b, c), group_id = await setup_group_with_members(client, size=3)

    payment = await create_payment(client, c["token"], group_id, b["id"], a["id"], 500)

    assert payment["created_by"] == c["id"]


async def test_currency_is_uppercased(client: AsyncClient):
    (a, b), group_id = await setup_group_with_members(client)

    payment = await create_payment(
        client, a["token"], group_id, b["id"], a["id"], 500, currency="chf"
    )

    assert payment["currency"] == "CHF"


@pytest.mark.parametrize(
    "overrides",
    [
        {"amount": 0},
        {"amount": -100},
        {"currency": "SWISS"},
        {"currency": None},
    ],
    ids=["zero_amount", "negative_amount", "invalid_currency", "missing_currency"],
)
async def test_invalid_payload(client: AsyncClient, overrides):
    (a, b), group_id = await setup_group_with_members(client)
    body = {**payment_body(b["id"], a["id"]), **overrides}
    body = {k: v for k, v in body.items() if v is not None}

    response = await post_payment(client, a["token"], group_id, body)

    assert response.status_code == 422


async def test_paying_yourself_is_rejected(client: AsyncClient):
    (a, _), group_id = await setup_group_with_members(client)

    response = await post_payment(
        client, a["token"], group_id, payment_body(a["id"], a["id"])
    )

    assert response.status_code == 422


@pytest.mark.parametrize("role", ["sender", "receiver"])
async def test_non_member_party_is_rejected(client: AsyncClient, role):
    (a, _), group_id = await setup_group_with_members(client)
    outsider = await make_authed_user(client, "z")

    body = (
        payment_body(outsider["id"], a["id"])
        if role == "sender"
        else payment_body(a["id"], outsider["id"])
    )
    response = await post_payment(client, a["token"], group_id, body)

    assert response.status_code == 422


async def test_inactive_member_party_is_rejected(
    client: AsyncClient, db_session: AsyncSession
):
    (a, b), group_id = await setup_group_with_members(client)

    user_b = await db_session.get(User, uuid.UUID(b["id"]))
    assert user_b is not None
    user_b.is_active = False
    await db_session.flush()

    response = await post_payment(
        client, a["token"], group_id, payment_body(b["id"], a["id"])
    )

    assert response.status_code == 422


# --------------------------------------------------------------------------------------
# List
# --------------------------------------------------------------------------------------


async def test_list_returns_group_payments(client: AsyncClient):
    (a, b), group_id = await setup_group_with_members(client)
    first = await create_payment(client, a["token"], group_id, b["id"], a["id"], 100)
    second = await create_payment(client, a["token"], group_id, a["id"], b["id"], 200)

    response = await client.get(
        f"/groups/{group_id}/payments", headers=auth_header(b["token"])
    )

    assert response.status_code == 200
    assert {p["id"] for p in response.json()} == {first["id"], second["id"]}


async def test_list_excludes_other_groups(client: AsyncClient):
    (a, b), group_id = await setup_group_with_members(client)
    other = await create_group(client, a["token"], "Other")
    await join_group(client, b["token"], other["invite_token"])

    mine = await create_payment(client, a["token"], group_id, b["id"], a["id"], 100)
    await create_payment(client, a["token"], other["id"], b["id"], a["id"], 100)

    response = await client.get(
        f"/groups/{group_id}/payments", headers=auth_header(a["token"])
    )

    assert [p["id"] for p in response.json()] == [mine["id"]]


async def test_list_empty(client: AsyncClient):
    (a, _), group_id = await setup_group_with_members(client)

    response = await client.get(
        f"/groups/{group_id}/payments", headers=auth_header(a["token"])
    )

    assert response.json() == []


# --------------------------------------------------------------------------------------
# Effect on balances
# --------------------------------------------------------------------------------------


async def test_payment_reduces_debt(client: AsyncClient):
    """B owes A 500; B pays 300; B still owes 200."""
    (a, b), group_id = await setup_group_with_members(client)
    await create_expense(
        client, a["token"], group_id, 1000, [(a["id"], 1000)], [a["id"], b["id"]]
    )

    await create_payment(client, b["token"], group_id, b["id"], a["id"], 300)

    entry = await get_entry(client, a["token"], group_id, "balances")
    assert balances_by_user(entry) == {a["id"]: 200, b["id"]: -200}


async def test_one_sender_two_receivers(client: AsyncClient):
    """Guards the GROUP BY in the payment aggregates. With one payment per
    sender, a query grouped by the wrong column still passes on SQLite."""
    (a, b, c), group_id = await setup_group_with_members(client, size=3)

    await create_payment(client, a["token"], group_id, a["id"], b["id"], 300)
    await create_payment(client, a["token"], group_id, a["id"], c["id"], 200)

    entry = await get_entry(client, a["token"], group_id, "balances")
    assert balances_by_user(entry) == {a["id"]: 500, b["id"]: -300, c["id"]: -200}


async def test_payment_nets_pairwise_debt(client: AsyncClient):
    (a, b), group_id = await setup_group_with_members(client)
    await create_expense(
        client, a["token"], group_id, 1000, [(a["id"], 1000)], [a["id"], b["id"]]
    )

    await create_payment(client, b["token"], group_id, b["id"], a["id"], 300)

    entry = await get_entry(client, a["token"], group_id, "debts")
    assert len(entry["transfers"]) == 1
    transfer = entry["transfers"][0]
    assert (transfer["from_user"], transfer["to_user"], transfer["amount"]) == (
        b["id"],
        a["id"],
        200,
    )


async def test_overpayment_reverses_the_debt(client: AsyncClient):
    """Payments aren't capped at what's owed: overpaying creates a debt the
    other way."""
    (a, b), group_id = await setup_group_with_members(client)
    await create_expense(
        client, a["token"], group_id, 1000, [(a["id"], 1000)], [a["id"], b["id"]]
    )

    await create_payment(client, b["token"], group_id, b["id"], a["id"], 700)

    entry = await get_entry(client, a["token"], group_id, "settlement")
    assert len(entry["transfers"]) == 1
    transfer = entry["transfers"][0]
    assert (transfer["from_user"], transfer["to_user"], transfer["amount"]) == (
        a["id"],
        b["id"],
        200,
    )


async def test_payment_in_other_currency_leaves_balance_untouched(client: AsyncClient):
    (a, b), group_id = await setup_group_with_members(client)
    await create_expense(
        client, a["token"], group_id, 1000, [(a["id"], 1000)], [a["id"], b["id"]]
    )

    await create_payment(
        client, b["token"], group_id, b["id"], a["id"], 500, currency="EUR"
    )

    chf = await get_entry(client, a["token"], group_id, "balances", "CHF")
    assert balances_by_user(chf) == {a["id"]: 500, b["id"]: -500}


# --------------------------------------------------------------------------------------
# End to end
# --------------------------------------------------------------------------------------


async def test_following_the_settlement_plan_settles_the_group(client: AsyncClient):
    """Record every transfer the settlement plan proposes as a payment. Every
    balance must reach zero, both views must go empty, and the group must become
    deletable. Exercises expenses, balances, the settlement algorithm,
    payments and the delete gate together."""
    (a, b, c), group_id = await setup_group_with_members(client, size=3)
    everyone = [a["id"], b["id"], c["id"]]

    await create_expense(
        client, a["token"], group_id, 9000, [(a["id"], 9000)], everyone
    )
    await create_expense(
        client, b["token"], group_id, 3001, [(b["id"], 2001), (c["id"], 1000)], everyone
    )
    await create_expense(
        client, c["token"], group_id, 600, [(c["id"], 600)], everyone, currency="EUR"
    )

    plan = await client.get(
        f"/groups/{group_id}/settlement", headers=auth_header(a["token"])
    )
    for entry in plan.json():
        for transfer in entry["transfers"]:
            await create_payment(
                client,
                a["token"],
                group_id,
                transfer["from_user"],
                transfer["to_user"],
                transfer["amount"],
                currency=entry["currency"],
            )

    for currency in ("CHF", "EUR"):
        balances = await get_entry(client, a["token"], group_id, "balances", currency)
        assert all(v == 0 for v in balances_by_user(balances).values()), currency

        for endpoint in ("settlement", "debts"):
            entry = await get_entry(client, a["token"], group_id, endpoint, currency)
            assert entry["transfers"] == [], (currency, endpoint)

    response = await client.delete(
        f"/groups/{group_id}", headers=auth_header(a["token"])
    )
    assert response.status_code == 204


# --------------------------------------------------------------------------------------
# Delete
# --------------------------------------------------------------------------------------


async def delete_payment(client: AsyncClient, token: str, group_id: str, payment_id):
    return await client.delete(
        f"/groups/{group_id}/payments/{payment_id}", headers=auth_header(token)
    )


async def test_creator_can_delete_payment(client: AsyncClient):
    (a, b), group_id = await setup_group_with_members(client)
    payment = await create_payment(client, b["token"], group_id, b["id"], a["id"], 500)

    response = await delete_payment(client, b["token"], group_id, payment["id"])
    listing = await client.get(
        f"/groups/{group_id}/payments", headers=auth_header(b["token"])
    )

    assert response.status_code == 204
    assert listing.json() == []


async def test_admin_can_delete_someone_elses_payment(client: AsyncClient):
    (admin, b), group_id = await setup_group_with_members(client)
    payment = await create_payment(
        client, b["token"], group_id, b["id"], admin["id"], 500
    )

    response = await delete_payment(client, admin["token"], group_id, payment["id"])

    assert response.status_code == 204


async def test_other_member_cannot_delete_payment(client: AsyncClient):
    (a, b, c), group_id = await setup_group_with_members(client, size=3)
    payment = await create_payment(client, b["token"], group_id, b["id"], a["id"], 500)

    response = await delete_payment(client, c["token"], group_id, payment["id"])

    assert response.status_code == 403


async def test_deleting_payment_restores_the_debt(client: AsyncClient):
    """B owes A 500, pays 300, then the payment is deleted: B owes 500 again."""
    (a, b), group_id = await setup_group_with_members(client)
    await create_expense(
        client, a["token"], group_id, 1000, [(a["id"], 1000)], [a["id"], b["id"]]
    )
    payment = await create_payment(client, b["token"], group_id, b["id"], a["id"], 300)

    await delete_payment(client, b["token"], group_id, payment["id"])

    entry = await get_entry(client, a["token"], group_id, "balances")
    assert balances_by_user(entry) == {a["id"]: 500, b["id"]: -500}


async def test_delete_payment_from_another_group_gets_404(client: AsyncClient):
    (a, b), group_id = await setup_group_with_members(client)
    other = await create_group(client, a["token"], "Other")
    await join_group(client, b["token"], other["invite_token"])
    foreign = await create_payment(
        client, a["token"], other["id"], b["id"], a["id"], 500
    )

    response = await delete_payment(client, a["token"], group_id, foreign["id"])

    assert response.status_code == 404


async def test_delete_nonexistent_payment_gets_404(client: AsyncClient):
    (a, _), group_id = await setup_group_with_members(client)

    response = await delete_payment(client, a["token"], group_id, uuid.uuid7())

    assert response.status_code == 404


async def test_delete_payment_as_non_member_gets_404(client: AsyncClient):
    (a, b), group_id = await setup_group_with_members(client)
    payment = await create_payment(client, a["token"], group_id, b["id"], a["id"], 500)
    outsider = await make_authed_user(client, "z")

    response = await delete_payment(client, outsider["token"], group_id, payment["id"])

    assert response.status_code == 404


async def test_delete_payment_unauthenticated(client: AsyncClient):
    response = await client.delete(f"/groups/{uuid.uuid7()}/payments/{uuid.uuid7()}")

    assert response.status_code == 401
