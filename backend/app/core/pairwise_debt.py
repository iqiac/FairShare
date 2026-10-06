import uuid
from dataclasses import dataclass

from app.core.exceptions import InvariantViolationError

type DebtGraph = dict[tuple[uuid.UUID, uuid.UUID], int]  # (from, to) -> cents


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


def net_pairwise_debts(attributed: DebtGraph) -> list[PairwiseDebt]:
    """Net debts per pair, then cancel debts that form a loop.

    If A owes B 20 and B owes A 10, the result is a single debt: A owes B 10.
    If A owes B, B owes C and C owes A, the smallest of the three is cancelled
    around the loop. Every user's net position is unchanged, and when all of
    them are zero the result is empty.

    Args:
        attributed: Combined (ower, payer) -> cents across all expenses and
            payments, as returned by attribute_expense and summed per pair.

    Returns:
        Remaining debts, amount always positive.
    """
    netted: DebtGraph = {}
    seen: set[frozenset[uuid.UUID]] = set()

    for (ower_id, payer_id), amount in attributed.items():
        pair = frozenset((ower_id, payer_id))
        if pair in seen:
            continue
        seen.add(pair)

        net = amount - attributed.get((payer_id, ower_id), 0)
        if net > 0:
            netted[ower_id, payer_id] = net
        elif net < 0:
            netted[payer_id, ower_id] = -net
        # net == 0: debts cancel exactly, nothing to settle

    _cancel_cycles(netted)

    return [
        PairwiseDebt(from_user=from_user, to_user=to_user, amount=amount)
        for (from_user, to_user), amount in netted.items()
    ]


def _cancel_cycles(debts: DebtGraph) -> None:
    """Remove every cycle from the debt graph, in place.

    Each round subtracts the smallest debt on one cycle from every debt on
    it, which deletes at least one edge, so this always terminates. Each user
    pays and receives the same amount less, so net positions are unchanged.
    """
    while (cycle := _find_cycle(debts)) is not None:
        edges = list(zip(cycle, cycle[1:] + cycle[:1], strict=True))
        smallest = min(debts[edge] for edge in edges)
        for edge in edges:
            debts[edge] -= smallest
            if debts[edge] == 0:
                del debts[edge]


def _find_cycle(debts: DebtGraph) -> list[uuid.UUID] | None:
    """Return the users along one cycle, in debt order, or None.

    Depth-first search; a neighbour already on the current path closes a
    cycle. Recursion depth is bounded by the number of group members.
    """
    graph: dict[uuid.UUID, list[uuid.UUID]] = {}
    for from_user, to_user in debts:
        graph.setdefault(from_user, []).append(to_user)

    path: list[uuid.UUID] = []
    on_path: set[uuid.UUID] = set()
    done: set[uuid.UUID] = set()

    def visit(user: uuid.UUID) -> list[uuid.UUID] | None:
        path.append(user)
        on_path.add(user)
        for creditor in graph.get(user, []):
            if creditor in on_path:
                return path[path.index(creditor) :]
            if creditor not in done and (cycle := visit(creditor)) is not None:
                return cycle
        path.pop()
        on_path.remove(user)
        done.add(user)
        return None

    for user in list(graph):
        if user not in done and (cycle := visit(user)) is not None:
            return cycle
    return None
