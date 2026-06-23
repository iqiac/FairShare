# ADR-005: ON DELETE RESTRICT on groups.admin_id

**Date:** June 2026

## Context

Every group has exactly one admin. If the admin's user row is deleted, the group is left in
an invalid state — no owner, no one to manage membership or delete the group.
 
## Decision

`groups.admin_id` uses `ON DELETE RESTRICT`. Deleting a user who admins any group is blocked
at the DB level. The application layer enforces a transfer-ownership or delete-group flow
before account deletion is permitted.
 
## Alternatives considered

- **ON DELETE CASCADE**: deletes the group (and all its members and history) when the admin
  leaves. Silent data loss for every other member — rejected.
- **ON DELETE SET NULL**: makes `admin_id` nullable, leaving the group ownerless. Requires
  handling the "no admin" state everywhere — complex and error-prone.
- **Application-only enforcement**: no DB constraint, just a check in the delete endpoint.
  Bypassed by raw SQL, migrations, or bugs — DB constraint is a required safety net.

## Consequences

- Account deletion requires an explicit ownership transfer or group deletion step.
- RESTRICT is enforced for all delete paths (ORM, raw SQL, migrations), not just application code.
