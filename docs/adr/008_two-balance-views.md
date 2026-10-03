# ADR-008: Offer both a settlement plan and pairwise debts

**Date:** Sep 2026

## Context

There are two defensible answers to "who pays whom". A settlement plan minimizes transfers
by matching the largest creditor against the largest debtor, ignoring who shared which
expense. Pairwise debts trace each debt back to the expenses it came from, at the cost of
more transfers. They disagree in practice: the settlement plan can tell C to pay A when
those two never shared an expense — correct arithmetic, but surprising to a user.

## Decision

Expose both, as separate endpoints backed by separate modules: `core/simplified_debt.py`
for `GET /groups/{group_id}/settlement`, `core/pairwise_debt.py` for `GET /groups/{group_id}/debts`.
Neither is the default; the client chooses.

## Alternatives considered

- **Settlement plan only**: fewest transfers, but a user who can't see why they owe a
  near-stranger is likely to distrust the number. Trust matters more here than transfer count.
- **Pairwise debts only**: fully explainable, but a group that has swapped payments for a
  week ends up with many small transfers a simplification would collapse.
- **One endpoint with a `?simplify=` flag**: same two code paths behind one route. The
  response shapes match today, but the views answer different questions, and a boolean
  hides that in the API.

## Consequences

- Two algorithms to maintain, and a cross-check worth testing: different transfer sets,
  identical net position per user.
- Pairwise attribution needs the raw payer and share rows, so `get_pairwise_debts` loads
  expenses with their relationships rather than reusing the aggregate query.
- Both views apply per currency (ADR-007), so each endpoint returns a list with one entry per currency.
- Attributing one expense across several payers rarely divides evenly, so it uses the same
  largest-remainder distribution as percentage splits.
