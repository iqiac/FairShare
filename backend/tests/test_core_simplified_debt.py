import uuid

import pytest
from helpers_util import ids

from app.core.exceptions import InvariantViolationError
from app.core.simplified_debt import simplify_debts


def assert_settles(balances: dict[uuid.UUID, int], transactions: list) -> None:
    final = dict(balances)
    for t in transactions:
        final[t.from_user] = final.get(t.from_user, 0) + t.amount
        final[t.to_user] = final.get(t.to_user, 0) - t.amount
    assert all(v == 0 for v in final.values()), final


# --------------------------------------------------------------------------------------
# Core behavior
# --------------------------------------------------------------------------------------


def test_empty_balances_returns_no_transactions():
    assert simplify_debts({}) == []


def test_all_zero_balances_returns_no_transactions():
    a, b, c = ids(3)
    assert simplify_debts({a: 0, b: 0, c: 0}) == []


def test_single_creditor_debtor_pair():
    a, b = ids(2)

    result = simplify_debts({a: 500, b: -500})

    assert len(result) == 1
    assert result[0].from_user == b
    assert result[0].to_user == a
    assert result[0].amount == 500


def test_one_payer_three_way_split():
    a, b, c = ids(3)
    balances = {a: 60, b: -30, c: -30}

    result = simplify_debts(balances)

    assert len(result) == 2
    assert all(t.to_user == a for t in result)
    assert {t.from_user for t in result} == {b, c}
    assert_settles(balances, result)


def test_debtor_owing_multiple_creditors():
    a, b, c = ids(3)
    balances = {a: 700, b: 300, c: -1000}

    result = simplify_debts(balances)

    assert all(t.from_user == c for t in result)
    assert sum(t.amount for t in result) == 1000
    assert_settles(balances, result)


def test_circular_debt_collapses():
    a, b, c = ids(3)
    balances = {a: -500, b: 0, c: 500}

    result = simplify_debts(balances)

    assert len(result) == 1
    assert result[0].from_user == a
    assert result[0].to_user == c
    assert result[0].amount == 500


def test_users_with_zero_balance_are_excluded():
    a, b, c = ids(3)

    result = simplify_debts({a: 300, b: 0, c: -300})

    assert all(b not in (t.from_user, t.to_user) for t in result)


# --------------------------------------------------------------------------------------
# Invariants across varied inputs
# --------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "amounts",
    [
        [100, -100],
        [60, -30, -30],
        [1000, -700, -300],
        [500, 500, -1000],
        [1, -1],
        [333, 333, 334, -500, -500],
        [10000, -1, -9999],
    ],
)
def test_transactions_always_settle_everyone(amounts):
    balances = dict(zip(ids(len(amounts)), amounts, strict=True))

    result = simplify_debts(balances)

    assert_settles(balances, result)


@pytest.mark.parametrize(
    "amounts",
    [
        [100, -100],
        [60, -30, -30],
        [1000, -700, -300],
        [333, 333, 334, -500, -500],
    ],
)
def test_all_transaction_amounts_are_positive(amounts):
    balances = dict(zip(ids(len(amounts)), amounts, strict=True))

    result = simplify_debts(balances)

    assert all(t.amount > 0 for t in result)


@pytest.mark.parametrize(
    "amounts",
    [
        [60, -30, -30],
        [1000, -700, -300],
        [500, 500, -1000],
        [333, 333, 334, -500, -500],
    ],
)
def test_transaction_count_at_most_n_minus_one(amounts):
    balances = dict(zip(ids(len(amounts)), amounts, strict=True))

    result = simplify_debts(balances)

    non_zero = sum(1 for v in balances.values() if v != 0)
    assert len(result) <= max(non_zero - 1, 0)


def test_no_self_transactions():
    amounts = [60, -30, -30]
    balances = dict(zip(ids(len(amounts)), amounts, strict=True))

    result = simplify_debts(balances)

    assert all(t.from_user != t.to_user for t in result)


# --------------------------------------------------------------------------------------
# Precondition
# --------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "amounts",
    [
        [100, -50],  # creditors exceed debtors
        [50, -100],  # debtors exceed creditors
        [100],  # lone creditor
        [-100],  # lone debtor
    ],
)
def test_non_zero_sum_raises(amounts):
    balances = dict(zip(ids(len(amounts)), amounts, strict=True))

    with pytest.raises(InvariantViolationError):
        simplify_debts(balances)
