# ADR-010: Browsers send token in an httpOnly cookie, other clients in Authorization header

**Date:** Oct 2026

## Context

The planned clients are the web frontend, the same frontend installed as a PWA on
phones, and possibly a native app later. A token that JavaScript can read, such as one
stored in `localStorage`, can be stolen by any script that ends up running on the page,
and users stay logged in for weeks on a phone.

## Decision

`POST /auth/session` puts the JWT in an `HttpOnly; Secure; SameSite=Strict` cookie and
returns only the user. `POST /auth/login` still returns the token in the body for
non-browser clients. `get_current_user` accepts either, preferring the `Authorization`
header when present.

## Alternatives considered

- **Bearer token in `localStorage`**: no backend changes, but a single XSS bug leaks
  every affected session for its full lifetime.
- **Cookie with CSRF tokens**: unnecessary here. The frontend and API are served from
  one origin, and `SameSite=Strict` keeps the cookie off requests started by other sites.

## Consequences

- The frontend never sees the token. It checks login state by calling `GET /users/me`.
- Same-origin serving is now a requirement, not just a deployment convenience.
- Logging out deletes the cookie on that device but doesn't revoke the token. A stolen
  token stays valid until it expires; revocation would need server-side sessions.
