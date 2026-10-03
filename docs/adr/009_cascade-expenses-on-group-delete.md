# ADR-009: Cascade expense history on group delete, gated on settled balances

**Date:** Sep 2026

## Context

`expenses.group_id` originally had no `ON DELETE` clause, so the database blocked deleting
any group that had ever recorded an expense — settled or not. That made deletion
unreachable in practice: a group that everyone has paid up can never be removed. The rule
worth enforcing is "nobody is owed anything", which is a balance question the database
cannot express as a constraint.

## Decision

`expenses.group_id` gets `ON DELETE CASCADE`. Before issuing the delete,
`group_service.delete` computes the group's balances and raises `409
GroupHasUnsettledBalancesError` unless every balance in every currency is zero. Only then
does the group, and the expense history under it, go away.

## Alternatives considered

- **Keep blocking on any expense row**: safe, but no settled group can ever be deleted,
  and the FK error has to be translated into a domain error that misstates the rule.
- **Soft-delete groups** (`is_deleted` flag), as with users (ADR-002): preserves history
  forever, but every group query needs the filter, and nobody asked to keep a settled
  group around.
- **Balance check with no cascade**: the check passes, then the FK rejects the delete
  anyway. The rule would decide nothing.

## Consequences

- Deleting a settled group destroys its expense history permanently. That is acceptable
  precisely because the balance check proved nothing is owed.
- The `IntegrityError` catch in `delete` is now unreachable in normal use, so it raises
  `InvariantViolationError` (500): reaching it means the app and the DB disagree.
- The check needs `balance_service`, so `group_service` imports it. The dependency is one-directional;
  `balance_service` takes an already authorized `Group` and imports no other service.
- SQLite ignores foreign keys unless asked, so tests enable `PRAGMA foreign_keys=ON` or
  the cascade silently does nothing there.
- The balance check and the delete are not atomic, so an expense created between them would be deleted unsettled.
  Acceptable at this scale.
