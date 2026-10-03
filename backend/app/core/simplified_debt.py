import heapq
import uuid
from dataclasses import dataclass

from app.core.exceptions import InvariantViolationError


@dataclass
class Transaction:
    from_user: uuid.UUID
    to_user: uuid.UUID
    amount: int  # cents


def simplify_debts(balances: dict[uuid.UUID, int]) -> list[Transaction]:
    """Compute a minimal-ish set of transactions that settles all balances.

    Args:
        balances: Net balance per user in a single currency, in cents.
            Positive means the user is owed money, negative means they owe.
            Must sum to zero.

    Returns:
        Transactions that bring every balance to zero. Empty if all
        balances are already zero.

    Note:
        Uses a greedy heuristic (match largest creditor to largest debtor),
        not a provable minimum — computing that is NP-hard.
    """
    # Defensive check. This should hold by construction - each expense's payer
    # amounts and share amounts sum to the same total (see expense_service) -
    # so a violation means a bug upstream, not bad user input. Fail loudly
    # rather than silently returning transactions that don't settle anyone.
    if sum(balances.values()) != 0:
        raise InvariantViolationError(
            "Internal error: group balances do not sum to zero"
        )

    # Max-heap via negation: heapq is a min-heap, so negate to pop the
    # largest creditor/debtor first. Tuple's second element (uuid) breaks
    # ties deterministically since UUIDs are orderable.
    creditors = [
        (-amount, user_id) for user_id, amount in balances.items() if amount > 0
    ]
    debtors = [(amount, user_id) for user_id, amount in balances.items() if amount < 0]

    heapq.heapify(creditors)
    heapq.heapify(debtors)

    transactions: list[Transaction] = []

    while creditors and debtors:
        neg_credit, creditor_id = heapq.heappop(creditors)
        neg_debt, debtor_id = heapq.heappop(debtors)

        credit = -neg_credit  # positive: amount this creditor is owed
        debt = -neg_debt  # positive: amount this debtor owes

        settled = min(credit, debt)
        transactions.append(
            Transaction(from_user=debtor_id, to_user=creditor_id, amount=settled)
        )

        remaining_credit = credit - settled
        remaining_debt = debt - settled

        if remaining_credit > 0:
            heapq.heappush(creditors, (-remaining_credit, creditor_id))
        if remaining_debt > 0:
            heapq.heappush(debtors, (-remaining_debt, debtor_id))

    return transactions
