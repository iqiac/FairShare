# Architecture decision records

One file per decision, numbered in the order they were made. Each records the context,
the decision, the alternatives that were rejected, and the consequences.

| # | Decision | Summary |
|---|---|---|
| [001](001_podman-over-docker-k3s.md) | Podman over Docker and K3s | Rootless containers on a single RPi4; no orchestrator |
| [002](002_soft-delete-users.md) | Soft-delete users | `is_active = false`; user rows are never hard-deleted |
| [003](003_invite-link-over-email.md) | Shareable invite link over email invites | A UUID token on the group; no email infrastructure |
| [004](004_domain-exceptions.md) | Domain exceptions over `HTTPException` | `AppError` subclasses carry their own status code |
| [005](005_service-layer.md) | Service layer between routes and models | All queries and business rules live in `app/services/` |
| [006](006_money-as-cents-multi-payer-splits.md) | Money as integer cents; multi-payer, three split types | Exact integer arithmetic; percentages as basis points |
| [007](007_per-currency-balances.md) | Balances per currency, never converted | No exchange rates; each currency settles independently |
| [008](008_two-balance-views.md) | Both a settlement plan and pairwise debts | Fewest transfers vs. traceable debts; the client picks |
| [009](009_cascade-expenses-on-group-delete.md) | Group deletion gated on settled balances | Settled groups delete and cascade their expense history |
| [010](010_session-cookie-auth.md) | HttpOnly cookie for browsers, Authorization header for other clients | `HttpOnly` session cookie; the frontend never sees the token |
