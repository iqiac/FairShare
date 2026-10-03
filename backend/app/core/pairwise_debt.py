import uuid
from dataclasses import dataclass

from app.core.exceptions import InvariantViolationError


@dataclass
class PairwiseDebt:
    from_user: uuid.UUID
    to_user: uuid.UUID
    amount: int  # cents


def attribute_expense(
    payers: list[tuple[uuid.UUID, int]], shares: list[tuple[uuid.UUID, int]]
) -> dict[tuple[uuid.UUID, uuid.UUID], int]:
    """Attribute one expense's debts to (ower, payer) pairs.

    Each ower owes each payer in proportion to how much that payer fronted.
    A user's debt to themselves is dropped - their own share is already
    covered by their own payment.

    Args:
        payers: (user_id, amount_paid) pairs. Must sum to the expense total.
        shares: (user_id, amount_owed) pairs. Must sum to the expense total.

    Returns:
        Maps (ower_id, payer_id) -> cents owed. Self-pairs are excluded.

    Note:
        Proportional amounts rarely divide evenly, so leftover cents are
        distributed by largest remainder (same method as percentage splits,
        see expense_service.compute_percentage_shares). This makes each
        ower's share distribute exactly across payers before self-pairs
        are dropped.
    """
    total = sum(paid for _, paid in payers)
    if sum(owed for _, owed in shares) != total:
        raise InvariantViolationError(
            "Internal error: Expense payer and share totals do not match"
        )
    if total == 0:
        return {}

    result: dict[tuple[uuid.UUID, uuid.UUID], int] = {}

    for ower_id, owed in shares:
        if owed == 0:
            continue

        # Proportional split of owed across payers, by payer contribution
        scaled = [owed * paid for _, paid in payers]
        floors = [v // total for v in scaled]
        remainders = [v % total for v in scaled]

        leftover = owed - sum(floors)
        order = sorted(range(len(payers)), key=lambda i: remainders[i], reverse=True)
        for i in range(leftover):
            floors[order[i]] += 1

        for (payer_id, _), amount in zip(payers, floors, strict=True):
            if payer_id == ower_id or amount == 0:
                continue  # You don't owe yourself
            key = (ower_id, payer_id)
            result[key] = result.get(key, 0) + amount

    return result


def net_pairwise_debts(
    attributed: dict[tuple[uuid.UUID, uuid.UUID], int],
) -> list[PairwiseDebt]:
    """Net opposing debts between each pair into a single direction.

    If A owes B 20 and B owes A 10, the result is a single debt: A owes B 10.
    Pairs that cancel exactly are omitted.

    Args:
        attributed: Combined (ower, payer) -> cents across all expenses,
            as returned by attribute_expense and summed per pair.

    Returns:
        One entry per pair with a non-zero net, amount always positive.
    """
    seen: set[frozenset[uuid.UUID]] = set()
    debts: list[PairwiseDebt] = []

    for (ower_id, payer_id), amount in attributed.items():
        pair = frozenset((ower_id, payer_id))
        if pair in seen:
            continue
        seen.add(pair)

        reverse = attributed.get((payer_id, ower_id), 0)
        net = amount - reverse

        if net > 0:
            debts.append(PairwiseDebt(from_user=ower_id, to_user=payer_id, amount=net))
        elif net < 0:
            debts.append(PairwiseDebt(from_user=payer_id, to_user=ower_id, amount=-net))
        # net == 0: debts cancel exactly, nothing to settle

    return debts
