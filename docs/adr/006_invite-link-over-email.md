# ADR-006: Shareable invite link over email invites

**Date:** June 2026

## Context

Groups need a way to add members. The two standard approaches are email invites (send a
one-time link to a specific address) and shareable links (anyone with the URL can join).
 
## Decision

Use a shareable UUID invite token stored on the group. Joining is a single authenticated
`POST /groups/join/{token}` request — no email infrastructure required.
 
## Alternatives considered

- **Email invites**: more secure (targeted), but requires email sending infrastructure
  (SMTP, transactional email service), invite tracking table, expiry logic, and resend flows.
  Significant complexity for a self-hosted app used by a known circle of friends.
- **Both**: email invites + shareable link. Ideal UX, but doubles the implementation surface.
  Can be added later once the core app is stable.

## Consequences

- No email infrastructure needed for MVP.
- Anyone who obtains the link can join — acceptable for a trusted friend group, not for
  large or public groups.
- Token can be regenerated to invalidate old links if the token is leaked.
- Email invites remain a viable future addition without schema changes (invite token stays on
  the group, email invite would be a separate table).
