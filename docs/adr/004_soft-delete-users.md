# ADR-004: Soft-delete users via is_active flag

**Date:** May 2026

## Context

Users accumulate FK references across groups, expenses, and settlements. Hard-deleting a user
risks breaking financial history that other group members depend on — who paid for what should
remain visible even after someone leaves the platform.

## Decision

Never hard-delete user rows. Set `is_active = false` to disable an account. Inactive users
cannot authenticate and are excluded from group operations, but their historical data remains
intact.
 
## Alternatives considered

- **Hard delete + CASCADE**: simple, but destroys expense history for the entire group when
  one user leaves. Unacceptable for a financial app.
- **Hard delete + SET NULL on FKs**: preserves rows but loses the identity of who paid or owes.
  "Unknown user paid €40" is not useful.
- **Hard delete + archiving**: copy user data to an archive table before deletion. Adds
  complexity with no benefit over soft-delete.

## Consequences

- Deleted accounts don't free up email/username — acceptable for a self-hosted app with a
  known user base.
- All auth checks must also verify `is_active` — handled centrally in `get_current_user`.
- DB storage grows slightly; negligible at this scale.
- A future admin interface could reactivate accounts trivially.
