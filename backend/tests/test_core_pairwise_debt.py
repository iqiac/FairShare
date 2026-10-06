import uuid

import pytest
from helpers_util import ids

from app.core.exceptions import InvariantViolationError
from app.core.pairwise_debt import PairwiseDebt, attribute_expense, net_pairwise_debts

# --------------------------------------------------------------------------------------
# attribute_expense
# --------------------------------------------------------------------------------------


def test_single_payer_equal_split():
    """A pays 90, split equally A/B/C. A's own 30 is dropped,
    so only B and C owe anything, 30 each."""
    a, b, c = ids(3)

    result = attribute_expense(
        payers=[(a, 90)],
        shares=[(a, 30), (b, 30), (c, 30)],
    )

    assert result == {(b, a): 30, (c, a): 30}


def test_two_payers_proportional_attribution():
    """A paid 60%, B paid 40%, so each ower owes in that ratio."""
    a, b, c = ids(3)

    result = attribute_expense(
        payers=[(a, 60), (b, 40)],
        shares=[(c, 100)],
    )

    assert result == {(c, a): 60, (c, b): 40}


def test_payer_who_also_owes_has_self_pair_dropped():
    a, b = ids(2)

    result = attribute_expense(
        payers=[(a, 60), (b, 40)],
        shares=[(a, 50), (b, 50)],
    )

    # A owes 50: 30 to A (dropped), 20 to B
    # B owes 50: 30 to A, 20 to B (dropped)
    assert result == {(a, b): 20, (b, a): 30}
    assert not any(ower == payer for ower, payer in result)


def test_zero_share_users_are_skipped():
    a, b, c = ids(3)

    result = attribute_expense(
        payers=[(a, 100)],
        shares=[(a, 50), (b, 50), (c, 0)],
    )

    assert all(ower != c for ower, _ in result)


def test_empty_payers_raises():
    a = ids(1)[0]

    with pytest.raises(InvariantViolationError, match="do not match"):
        attribute_expense(payers=[], shares=[(a, 100)])


def test_empty_payers_and_shares_returns_empty():
    assert attribute_expense(payers=[], shares=[]) == {}


def test_zero_total_returns_empty():
    a, b = ids(2)

    assert attribute_expense(payers=[(a, 0)], shares=[(b, 0)]) == {}


def test_remainder_distributed_by_largest_remainder():
    """d owes 10, split across payers who fronted 90/5/5. Floors give 9/0/0
    with 1 cent left; the 90 payer's remainder is 0, so the leftover goes
    to a 5 payer - not to the largest contributor."""
    a, b, c, d, e = ids(5)

    result = attribute_expense(
        payers=[(a, 90), (b, 5), (c, 5)],
        shares=[(d, 10), (e, 90)],
    )

    d_attributed = {payer: v for (ower, payer), v in result.items() if ower == d}
    assert sum(d_attributed.values()) == 10
    assert d_attributed[a] == 9
    assert sum(v for payer, v in d_attributed.items() if payer in (b, c)) == 1


@pytest.mark.parametrize(
    ("payers_amounts", "shares_amounts"),
    [
        ([100], [50, 50]),
        ([60, 40], [33, 33, 34]),
        ([90, 5, 5], [25, 25, 25, 25]),
        ([1], [1]),
        ([333, 333, 334], [500, 500]),
    ],
)
def test_ower_attribution_sums_to_owed_when_no_self_overlap(
    payers_amounts, shares_amounts
):
    """With disjoint payer and ower sets, nothing is dropped, so each ower's
    attributed total must exactly equal their amount_owed - no cents lost
    or invented by the remainder distribution."""
    payer_ids = ids(len(payers_amounts))
    ower_ids = ids(len(shares_amounts))

    payers = list(zip(payer_ids, payers_amounts, strict=True))
    shares = list(zip(ower_ids, shares_amounts, strict=True))

    result = attribute_expense(payers, shares)

    for ower_id, owed in shares:
        attributed = sum(v for (o, _), v in result.items() if o == ower_id)
        assert attributed == owed


def test_attribution_matches_net_balances():
    """Cross-check against the paid-minus-owed view: netting all pairwise
    attributions per user must reproduce each user's net balance."""
    a, b, c = ids(3)
    payers = [(a, 60), (b, 40)]
    shares = [(a, 30), (b, 30), (c, 40)]

    result = attribute_expense(payers, shares)

    paid = dict(payers)
    owed = dict(shares)
    for user in (a, b, c):
        expected = paid.get(user, 0) - owed.get(user, 0)
        owes_out = sum(v for (o, _), v in result.items() if o == user)
        owed_in = sum(v for (_, p), v in result.items() if p == user)
        assert owed_in - owes_out == expected


# --------------------------------------------------------------------------------------
# net_pairwise_debts
# --------------------------------------------------------------------------------------


def test_one_directional_debt_passes_through():
    a, b = ids(2)

    result = net_pairwise_debts({(a, b): 50})

    assert len(result) == 1
    assert (result[0].from_user, result[0].to_user, result[0].amount) == (a, b, 50)


def test_opposing_debts_are_netted():
    a, b = ids(2)

    result = net_pairwise_debts({(a, b): 20, (b, a): 10})

    assert len(result) == 1
    assert (result[0].from_user, result[0].to_user, result[0].amount) == (a, b, 10)


def test_opposing_debts_net_in_the_other_direction():
    a, b = ids(2)

    result = net_pairwise_debts({(a, b): 10, (b, a): 25})

    assert len(result) == 1
    assert (result[0].from_user, result[0].to_user, result[0].amount) == (b, a, 15)


def test_exactly_cancelling_debts_are_omitted():
    a, b = ids(2)

    assert net_pairwise_debts({(a, b): 30, (b, a): 30}) == []


def test_empty_input_returns_empty():
    assert net_pairwise_debts({}) == []


def test_each_pair_appears_at_most_once():
    a, b, c = ids(3)

    result = net_pairwise_debts({(a, b): 20, (b, a): 5, (a, c): 10, (c, a): 40})

    pairs = [frozenset((d.from_user, d.to_user)) for d in result]
    assert len(pairs) == len(set(pairs))


def test_multiple_independent_pairs_all_returned():
    a, b, c, d = ids(4)

    result = net_pairwise_debts({(a, b): 10, (c, d): 20})

    assert len(result) == 2
    assert {(x.from_user, x.to_user, x.amount) for x in result} == {
        (a, b, 10),
        (c, d, 20),
    }


@pytest.mark.parametrize(
    "attributed_amounts",
    [
        {"ab": 20, "ba": 10},
        {"ab": 5, "ba": 5},
        {"ab": 100, "ba": 0},
        {"ab": 0, "ba": 75},
    ],
)
def test_amounts_are_always_positive(attributed_amounts):
    """Direction lives in from_user/to_user, never in the sign of amount."""
    a, b = ids(2)
    attributed = {}
    if attributed_amounts["ab"]:
        attributed[a, b] = attributed_amounts["ab"]
    if attributed_amounts["ba"]:
        attributed[b, a] = attributed_amounts["ba"]

    result = net_pairwise_debts(attributed)

    assert all(d.amount > 0 for d in result)


def test_no_self_debts_in_output():
    a, b, c = ids(3)

    result = net_pairwise_debts({(a, b): 20, (b, c): 15, (c, a): 5})

    assert all(d.from_user != d.to_user for d in result)


def net_positions(debts) -> dict[uuid.UUID, int]:
    """Net cents per user: positive means owed money. Zero entries dropped."""
    positions: dict[uuid.UUID, int] = {}
    for d in debts:
        positions[d.from_user] = positions.get(d.from_user, 0) - d.amount
        positions[d.to_user] = positions.get(d.to_user, 0) + d.amount
    return {user: v for user, v in positions.items() if v}


def test_equal_cycle_cancels_completely():
    a, b, c = ids(3)

    assert net_pairwise_debts({(a, b): 30, (b, c): 30, (c, a): 30}) == []


def test_unequal_cycle_cancels_its_smallest_debt():
    """The smallest debt on the loop (5) is subtracted from all three."""
    a, b, c = ids(3)

    result = net_pairwise_debts({(a, b): 20, (b, c): 15, (c, a): 5})

    assert {(d.from_user, d.to_user, d.amount) for d in result} == {
        (a, b, 15),
        (b, c, 10),
    }


def test_settling_via_the_settlement_plan_leaves_no_debts():
    """Regression: paying exactly what /settlement proposed used to leave
    B -> A -> C -> B at 334 each, although every balance was zero."""
    a, b, c = ids(3)
    attributed = {(b, a): 334, (a, c): 334, (c, b): 334}

    assert net_pairwise_debts(attributed) == []


@pytest.mark.parametrize(
    "edges",
    [
        [("a", "b", 20), ("b", "c", 15), ("c", "a", 5)],
        [("a", "b", 10), ("b", "a", 4), ("b", "c", 7), ("c", "d", 3), ("d", "b", 9)],
        [("a", "b", 5), ("b", "c", 5), ("c", "d", 5), ("d", "a", 5), ("a", "c", 2)],
    ],
    ids=["triangle", "two_loops", "square_with_chord"],
)
def test_cycle_cancellation_preserves_net_positions(edges):
    users = dict(zip("abcd", ids(4), strict=True))
    attributed: dict[tuple[uuid.UUID, uuid.UUID], int] = {}
    for ower, payer, amount in edges:
        key = (users[ower], users[payer])
        attributed[key] = attributed.get(key, 0) + amount

    expected = net_positions(
        PairwiseDebt(from_user=o, to_user=p, amount=v)
        for (o, p), v in attributed.items()
    )

    assert net_positions(net_pairwise_debts(attributed)) == expected
