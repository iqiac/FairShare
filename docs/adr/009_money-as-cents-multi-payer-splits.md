# ADR-009: Store money as integer cents; support multiple payers and thress split types

**Date:** Sep 2026

## Context

Expense amounts need to be split among group members and always sum back exactly to
the original total, regardless of how many people are involved or how uneven the split
is. This requires deciding how money is represented (`float`, `Numeric`, or integer
cents), and whether an expense can have more than one payer and more than one way of
being split.
 
## Decision
Store all monetary values as `int` cents (`expenses.amount`, `expense_payers.amount_paid`,
`expense_shares.amount_owed`). Support multiple payers per expense via a separate
`expense_payers` table, and three split types (`equal`, `exact`, `percentage`) via
`expenses.split_type`, all persisted as `expense_shares` rows regardless of which type
produced them. Percentages are supplied as basis points (10000 = 100%), not decimals,
for the same reason amounts are cents rather than floats.
 
## Alternatives considered

- **`Numeric`/`Decimal` columns**: avoids the worst float rounding issues, but still
  requires care mixing `Decimal` and `float`, and every split/balance calculation has to
  reason about decimal places. Integer cents keep all arithmetic as plain integers.
- **Single `paid_by` column on `expenses`**: simpler, but doesn't support expenses
  funded by more than one person — a common real case. Retrofitting later would need a
  breaking migration and backfill.
- **Equal splits only**: simplest to build, but doesn't match how groups actually split
  costs (uneven rent, itemized bills).

## Consequences

- All money arithmetic in the codebase is exact integer arithmetic — no floating-point
  rounding risk anywhere in split or balance logic.
- Cents must be converted to a display format at the API boundary; this happens in one
  place (response serialization), not scattered through business logic.
- `expense_payers` and `expense_shares` being separate tables means payers and owers can
  be different people for the same expense, which multi-payer support requires.
- Multi-currency support isn't addressed here — minor-unit conventions differ by
  currency and would need explicit handling later.
