# ADR-002: Soft-delete users, with the database refusing hard deletes

**Date:** May 2026

## Context

Users are referenced by groups, as admin and as members, and by every expense they paid
for or share in. Hard-deleting a user would break financial history the rest of the group
depends on: who paid for what must stay visible after someone leaves.

## Decision

Never hard-delete user rows; set `is_active = false` instead. Inactive users cannot
authenticate and cannot be added to new expenses. Their memberships and existing balances
remain, since those debts are still owed.

As a safety net against raw SQL and future code paths, `groups.admin_id` is
`ON DELETE RESTRICT` and the expense `user_id` foreign keys have no `ON DELETE` clause, so
the database refuses to delete any user who admins a group or appears in an expense.

## Alternatives considered

- **Hard delete with CASCADE**: destroys the whole group's expense history when one user
  leaves.
- **Hard delete with SET NULL**: keeps the rows but loses who paid or owes.
  "Unknown user paid 40 CHF" is not useful.
- **CASCADE or SET NULL on `groups.admin_id`**: either deletes every member's group or
  leaves it without an owner. Refusing the delete is safer than both.

## Consequences

- Deactivated accounts keep their email and username.
- `is_active` is checked at login and on every authenticated request (`get_current_user`).
- Deactivating an admin leaves the group with an admin who cannot log in. There is no
  deactivation endpoint yet; when one is added, it must block, transfer ownership, or
  reassign the admin first.
