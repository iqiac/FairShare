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

# Balances are tested only through the API: balance_service is a thin layer
# over SQL aggregation plus the pure functions tested in test_core_*.

ENDPOINTS = ["balances", "settlement", "debts"]


async def get_entry(
    client: AsyncClient,
    token: str,
    group_id: str,
    endpoint: str,
    currency: str = "CHF",
) -> dict:
    """Fetch one endpoint and return the entry for a single currency."""
    response = await client.get(
        f"/groups/{group_id}/{endpoint}", headers=auth_header(token)
    )
    assert response.status_code == 200, response.json()
    return next(e for e in response.json() if e["currency"] == currency)


def balances_by_user(entry: dict) -> dict[str, int]:
    return {b["user_id"]: b["amount"] for b in entry["balances"]}


def assert_settles(balances: dict[str, int], transfers: list[dict]) -> None:
    """Every transfer applied to the starting balances must bring everyone to
    zero. Checks the property rather than an exact transfer list, which would
    be brittle to tie-breaking order."""
    final = dict(balances)
    for t in transfers:
        final[t["from_user"]] = final.get(t["from_user"], 0) + t["amount"]
        final[t["to_user"]] = final.get(t["to_user"], 0) - t["amount"]
    assert all(v == 0 for v in final.values()), final


# --------------------------------------------------------------------------------------
# Authentication and authorization
# --------------------------------------------------------------------------------------


@pytest.mark.parametrize("endpoint", ENDPOINTS)
async def test_unauthenticated(client: AsyncClient, endpoint):
    response = await client.get(f"/groups/{uuid.uuid7()}/{endpoint}")

    assert response.status_code == 401


@pytest.mark.parametrize("endpoint", ENDPOINTS)
async def test_non_member_gets_404(client: AsyncClient, endpoint):
    """Same response as a nonexistent group, so existence isn't leaked."""
    _, group_id = await setup_group_with_members(client)
    outsider = await make_authed_user(client, "z")

    response = await client.get(
        f"/groups/{group_id}/{endpoint}", headers=auth_header(outsider["token"])
    )

    assert response.status_code == 404


@pytest.mark.parametrize("endpoint", ENDPOINTS)
async def test_nonexistent_group_gets_404(client: AsyncClient, endpoint):
    member = await make_authed_user(client, "a")

    response = await client.get(
        f"/groups/{uuid.uuid7()}/{endpoint}", headers=auth_header(member["token"])
    )

    assert response.status_code == 404


@pytest.mark.parametrize("endpoint", ENDPOINTS)
async def test_any_member_can_read(client: AsyncClient, endpoint):
    """Not just the admin."""
    (a, b), group_id = await setup_group_with_members(client)
    await create_expense(
        client, a["token"], group_id, 1000, [(a["id"], 1000)], [a["id"], b["id"]]
    )

    response = await client.get(
        f"/groups/{group_id}/{endpoint}", headers=auth_header(b["token"])
    )

    assert response.status_code == 200


@pytest.mark.parametrize("endpoint", ENDPOINTS)
async def test_group_without_expenses_returns_empty_list(client: AsyncClient, endpoint):
    (a, _), group_id = await setup_group_with_members(client)

    response = await client.get(
        f"/groups/{group_id}/{endpoint}", headers=auth_header(a["token"])
    )

    assert response.status_code == 200
    assert response.json() == []


# --------------------------------------------------------------------------------------
# /balances
# --------------------------------------------------------------------------------------


async def test_balances_single_payer_equal_split(client: AsyncClient):
    (a, b), group_id = await setup_group_with_members(client)

    await create_expense(
        client, a["token"], group_id, 1000, [(a["id"], 1000)], [a["id"], b["id"]]
    )

    entry = await get_entry(client, a["token"], group_id, "balances")
    assert balances_by_user(entry) == {a["id"]: 500, b["id"]: -500}


async def test_balances_multiple_payers(client: AsyncClient):
    """Both owe 500; A fronted 600, B fronted 400."""
    (a, b), group_id = await setup_group_with_members(client)

    await create_expense(
        client,
        a["token"],
        group_id,
        1000,
        [(a["id"], 600), (b["id"], 400)],
        [a["id"], b["id"]],
    )

    entry = await get_entry(client, a["token"], group_id, "balances")
    assert balances_by_user(entry) == {a["id"]: 100, b["id"]: -100}


async def test_balances_accumulate_across_expenses(client: AsyncClient):
    (a, b), group_id = await setup_group_with_members(client)
    participants = [a["id"], b["id"]]

    await create_expense(
        client, a["token"], group_id, 1000, [(a["id"], 1000)], participants
    )
    await create_expense(
        client, b["token"], group_id, 400, [(b["id"], 400)], participants
    )

    # A: paid 1000, owes 700 -> +300. B: paid 400, owes 700 -> -300
    entry = await get_entry(client, a["token"], group_id, "balances")
    assert balances_by_user(entry) == {a["id"]: 300, b["id"]: -300}


async def test_balances_exact_split(client: AsyncClient):
    (a, b), group_id = await setup_group_with_members(client)

    await create_expense(
        client,
        a["token"],
        group_id,
        1000,
        [(a["id"], 1000)],
        raw_shares=[(a["id"], 400), (b["id"], 600)],
        split_type="exact",
    )

    entry = await get_entry(client, a["token"], group_id, "balances")
    assert balances_by_user(entry) == {a["id"]: 600, b["id"]: -600}


async def test_balances_exclude_other_groups(client: AsyncClient):
    (a, b), group_id = await setup_group_with_members(client)
    other = await create_group(client, a["token"], "Other")
    await join_group(client, b["token"], other["invite_token"])
    participants = [a["id"], b["id"]]

    await create_expense(
        client, a["token"], group_id, 1000, [(a["id"], 1000)], participants
    )
    await create_expense(
        client, a["token"], other["id"], 5000, [(a["id"], 5000)], participants
    )

    entry = await get_entry(client, a["token"], group_id, "balances")
    assert balances_by_user(entry) == {a["id"]: 500, b["id"]: -500}


async def test_balances_sum_to_zero(client: AsyncClient):
    """The invariant simplify_debts asserts on. Odd amounts so remainder
    distribution is actually exercised."""
    (a, b, c), group_id = await setup_group_with_members(client, size=3)

    await create_expense(
        client,
        a["token"],
        group_id,
        1000,
        [(a["id"], 700), (b["id"], 300)],
        [a["id"], b["id"], c["id"]],
    )
    await create_expense(
        client, c["token"], group_id, 555, [(c["id"], 555)], [a["id"], c["id"]]
    )

    entry = await get_entry(client, a["token"], group_id, "balances")
    assert sum(balances_by_user(entry).values()) == 0


async def test_balances_response_shape(client: AsyncClient):
    (a, b), group_id = await setup_group_with_members(client)
    await create_expense(
        client, a["token"], group_id, 1000, [(a["id"], 1000)], [a["id"], b["id"]]
    )

    response = await client.get(
        f"/groups/{group_id}/balances", headers=auth_header(a["token"])
    )
    body = response.json()

    assert set(body[0]) == {"currency", "balances"}
    assert set(body[0]["balances"][0]) == {"user_id", "amount"}


# --------------------------------------------------------------------------------------
# /settlement
# --------------------------------------------------------------------------------------


async def test_settlement_settles_all_balances(client: AsyncClient):
    (a, b, c), group_id = await setup_group_with_members(client, size=3)

    await create_expense(
        client,
        a["token"],
        group_id,
        900,
        [(a["id"], 900)],
        [a["id"], b["id"], c["id"]],
    )
    await create_expense(
        client, b["token"], group_id, 300, [(b["id"], 300)], [b["id"], c["id"]]
    )

    balances = await get_entry(client, a["token"], group_id, "balances")
    settlement = await get_entry(client, a["token"], group_id, "settlement")

    assert_settles(balances_by_user(balances), settlement["transfers"])


async def test_settlement_minimizes_transfers(client: AsyncClient):
    """One payer, three-way split settles in 2 transfers, not 3 - what makes
    it a settlement plan rather than a debt list."""
    (a, b, c), group_id = await setup_group_with_members(client, size=3)

    await create_expense(
        client,
        a["token"],
        group_id,
        900,
        [(a["id"], 900)],
        [a["id"], b["id"], c["id"]],
    )

    entry = await get_entry(client, a["token"], group_id, "settlement")

    assert len(entry["transfers"]) == 2
    assert all(t["to_user"] == a["id"] for t in entry["transfers"])


async def test_settlement_empty_when_already_settled(client: AsyncClient):
    """Everyone fronted exactly their own share."""
    (a, b), group_id = await setup_group_with_members(client)

    await create_expense(
        client,
        a["token"],
        group_id,
        1000,
        [(a["id"], 500), (b["id"], 500)],
        [a["id"], b["id"]],
    )

    entry = await get_entry(client, a["token"], group_id, "settlement")
    assert entry["transfers"] == []


# --------------------------------------------------------------------------------------
# /debts
# --------------------------------------------------------------------------------------


async def test_debts_single_payer(client: AsyncClient):
    (a, b), group_id = await setup_group_with_members(client)

    await create_expense(
        client, a["token"], group_id, 1000, [(a["id"], 1000)], [a["id"], b["id"]]
    )

    entry = await get_entry(client, a["token"], group_id, "debts")

    assert entry["transfers"] == [
        {"from_user": b["id"], "to_user": a["id"], "amount": 500}
    ]


async def test_debts_net_across_expenses(client: AsyncClient):
    """A covers B on one expense, B covers A on another - these net into a
    single debt rather than two opposing ones."""
    (a, b), group_id = await setup_group_with_members(client)
    participants = [a["id"], b["id"]]

    await create_expense(
        client, a["token"], group_id, 1000, [(a["id"], 1000)], participants
    )  # B owes A 500
    await create_expense(
        client, b["token"], group_id, 600, [(b["id"], 600)], participants
    )  # A owes B 300

    entry = await get_entry(client, a["token"], group_id, "debts")

    assert entry["transfers"] == [
        {"from_user": b["id"], "to_user": a["id"], "amount": 200}
    ]


async def test_debts_trace_to_actual_payer(client: AsyncClient):
    """C only shared an expense B fronted, so C owes B - not A, the larger
    overall creditor. This is what distinguishes /debts from /settlement."""
    (a, b, c), group_id = await setup_group_with_members(client, size=3)

    await create_expense(
        client, a["token"], group_id, 1000, [(a["id"], 1000)], [a["id"], b["id"]]
    )
    await create_expense(
        client, b["token"], group_id, 400, [(b["id"], 400)], [b["id"], c["id"]]
    )

    entry = await get_entry(client, a["token"], group_id, "debts")

    c_transfers = [
        t for t in entry["transfers"] if c["id"] in (t["from_user"], t["to_user"])
    ]
    assert c_transfers == [{"from_user": c["id"], "to_user": b["id"], "amount": 200}]


async def test_debts_agree_with_balances_per_user(client: AsyncClient):
    """The two views produce different transfer sets, but each user's net
    position must be identical in both."""
    members, group_id = await setup_group_with_members(client, size=3)
    a, b, c = members
    participants = [m["id"] for m in members]

    await create_expense(
        client, a["token"], group_id, 900, [(a["id"], 900)], participants
    )
    await create_expense(
        client,
        b["token"],
        group_id,
        500,
        [(b["id"], 300), (c["id"], 200)],
        participants,
    )

    balances = balances_by_user(
        await get_entry(client, a["token"], group_id, "balances")
    )
    transfers = (await get_entry(client, a["token"], group_id, "debts"))["transfers"]

    for m in members:
        owed_in = sum(t["amount"] for t in transfers if t["to_user"] == m["id"])
        owes_out = sum(t["amount"] for t in transfers if t["from_user"] == m["id"])
        assert owed_in - owes_out == balances[m["id"]]


@pytest.mark.parametrize("endpoint", ["settlement", "debts"])
async def test_transfer_response_shape(client: AsyncClient, endpoint):
    (a, b), group_id = await setup_group_with_members(client)
    await create_expense(
        client, a["token"], group_id, 1000, [(a["id"], 1000)], [a["id"], b["id"]]
    )

    response = await client.get(
        f"/groups/{group_id}/{endpoint}", headers=auth_header(a["token"])
    )
    body = response.json()

    assert set(body[0]) == {"currency", "transfers"}
    assert set(body[0]["transfers"][0]) == {"from_user", "to_user", "amount"}


# --------------------------------------------------------------------------------------
# Multi-currency
# --------------------------------------------------------------------------------------


async def add_chf_and_usd_expenses(client, a, b, group_id) -> None:
    """A fronts 1000 CHF, B fronts 600 USD, both split equally."""
    participants = [a["id"], b["id"]]
    await create_expense(
        client,
        a["token"],
        group_id,
        1000,
        [(a["id"], 1000)],
        participants,
        currency="CHF",
    )
    await create_expense(
        client,
        b["token"],
        group_id,
        600,
        [(b["id"], 600)],
        participants,
        currency="USD",
    )


@pytest.mark.parametrize("endpoint", ENDPOINTS)
async def test_currencies_returned_separately(client: AsyncClient, endpoint):
    (a, b), group_id = await setup_group_with_members(client)
    await add_chf_and_usd_expenses(client, a, b, group_id)

    response = await client.get(
        f"/groups/{group_id}/{endpoint}", headers=auth_header(a["token"])
    )

    assert {e["currency"] for e in response.json()} == {"CHF", "USD"}


async def test_currency_balances_are_independent(client: AsyncClient):
    """A CHF debt and a USD debt between the same people are never netted."""
    (a, b), group_id = await setup_group_with_members(client)
    await add_chf_and_usd_expenses(client, a, b, group_id)

    chf = await get_entry(client, a["token"], group_id, "balances", "CHF")
    usd = await get_entry(client, a["token"], group_id, "balances", "USD")

    assert balances_by_user(chf) == {a["id"]: 500, b["id"]: -500}
    assert balances_by_user(usd) == {a["id"]: -300, b["id"]: 300}


async def test_currencies_settle_in_opposite_directions(client: AsyncClient):
    """A is creditor in CHF and debtor in USD - a single netted view would
    wrongly collapse these into one."""
    (a, b), group_id = await setup_group_with_members(client)
    await add_chf_and_usd_expenses(client, a, b, group_id)

    chf = await get_entry(client, a["token"], group_id, "settlement", "CHF")
    usd = await get_entry(client, a["token"], group_id, "settlement", "USD")

    assert chf["transfers"][0]["to_user"] == a["id"]
    assert usd["transfers"][0]["to_user"] == b["id"]


async def test_currency_case_is_normalized(client: AsyncClient):
    """'chf' and 'CHF' must land in the same balance set."""
    (a, b), group_id = await setup_group_with_members(client)
    participants = [a["id"], b["id"]]

    await create_expense(
        client,
        a["token"],
        group_id,
        1000,
        [(a["id"], 1000)],
        participants,
        currency="CHF",
    )
    await create_expense(
        client,
        a["token"],
        group_id,
        1000,
        [(a["id"], 1000)],
        participants,
        currency="chf",
    )

    response = await client.get(
        f"/groups/{group_id}/balances", headers=auth_header(a["token"])
    )

    assert [e["currency"] for e in response.json()] == ["CHF"]
