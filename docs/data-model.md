# Data model

## Current schema

```mermaid
erDiagram
  users {
    uuid id PK
    string email
    string username
    string hashed_password
    bool  is_active
    timestamp created_at
  }
  groups {
    uuid id PK
    string name
    uuid admin_id FK
    uuid invite_token
    timestamp created_at
  }
  group_members {
    uuid group_id FK
    uuid user_id FK
    timestamp joined_at
  }
  expenses {
    uuid id PK
    uuid group_id FK
    string description
    int amount
    string currency
    enum split_type
    uuid created_by FK
    timestamp created_at
  }
  expense_payers {
    uuid id PK
    uuid expense_id FK
    uuid user_id FK
    int amount_paid
  }
  expense_shares {
    uuid id PK
    uuid expense_id FK
    uuid user_id FK
    int amount_owed
  }

  users ||--o{ groups : "admins"
  users ||--o{ group_members : "belongs to"
  groups ||--o{ group_members : "has"
  groups ||--o{ expenses : "has"
  users ||--o{ expenses : "created"
  expenses ||--o{ expense_payers : "paid by"
  expenses ||--o{ expense_shares : "owed by"
  users ||--o{ expense_payers : "paid"
  users ||--o{ expense_shares : "owes"
```

## Table descriptions

### users

Stores registered accounts. Passwords are stored as argon2 hashes - the plaintext is never persisted.
`is_active` allows accounts to be disabled without deletion.

| Column | Type | Notes |
|---|---|---|
| `id` | `uuid` | Primary key, generated with uuid7 in Python - used as the JWT subject |
| `email` | `varchar(255)` | Unique, indexed - used for login |
| `username` | `varchar(50)` | Unique, indexed - used for login |
| `hashed_password` | `varchar(255)` | argon2id hash, never the plaintext |
| `is_active` | `bool` | Inactive users cannot authenticate |
| `created_at` | `timestamp` | Set by the application and the DB (`server_default=func.now()`) |

---

### groups

A group represents a shared expense pool between members.
The `invite_token` is a UUID used to generate a shareable join link - anyone with the link can join

| Column | Type | Notes |
|---|---|---|
| `id` | `uuid` | PK, generated with `uuid7` |
| `name` | `varchar(50)` | Display name of the group |
| `admin_id` | `uuid` | FK -> `users.id`, `ON DELETE RESTRICT` - group must be transferred before admin deletion |
| `invite_token` | `uuid` | Unique, indexed - shared as a join link |
| `created_at` | `timestamptz` | Set by Python and DB |

---

### group_members

Association table between users and groups. Composite PK (group_id, user_id) prevents duplicate membership.

| Column | Type | Notes |
|---|---|---|
| `group_id` | `uuid` | FK -> `groups.id`, `ON DELETE CASCADE` - membership removed when group deleted |
| `user_id` | `uuid` | FK -> `users.id`, `ON DELETE CASCADE` - membership removed when user deleted |
| `joined_at` | `timestamptz` | Set by Python and DB |

---

### expenses

A single shared cost within a group. `amount` is stored as integer cents (see [ADR-009](adr/009_money-as-cents-multi-payer-splits.md)). `split_type` determines how `expense_shares` were computed at creation time (see [Splitting logic](#splitting-logic) below); once persisted, downstream balance logic treats all split types identically.

| Column | Type | Notes |
|---|---|---|
| `id` | `uuid` | PK, generated with `uuid7` |
| `group_id` | `uuid` | FK -> `groups.id`, no `ON DELETE` clause (see [Cascade behavior](#cascade-behavior)) |
| `description` | `varchar(255)` | Free-text label for the expense |
| `amount` | `int` | Total cost in cents |
| `currency` | `varchar(3)` | ISO 4217 code, e.g. `CHF` |
| `split_type` | `enum('equal','exact','percentage')` | How `expense_shares` were computed |
| `created_by` | `uuid` | FK -> `users.id`, no `ON DELETE` clause |
| `created_at` | `timestamptz` | Set by Python and DB |

---

### expense_payers

Who actually fronted money for an expense, and how much. An expense can have multiple payers; `sum(amount_paid)` across an expense's payers must always equal `expenses.amount` (enforced at the service layer, not the DB).

| Column | Type | Notes |
|---|---|---|
| `id` | `uuid` | PK, generated with `uuid7` |
| `expense_id` | `uuid` | FK -> `expenses.id`, `ON DELETE CASCADE` - removed when the expense is deleted |
| `user_id` | `uuid` | FK -> `users.id`, no `ON DELETE` clause |
| `amount_paid` | `int` | Cents this user paid toward the expense |

---

### expense_shares

Who owes how much of an expense, regardless of split type. This is the table balance calculations read from — once a share is persisted, it no longer matters whether it came from an equal, exact, or percentage split.

| Column | Type | Notes |
|---|---|---|
| `id` | `uuid` | PK, generated with `uuid7` |
| `expense_id` | `uuid` | FK -> `expenses.id`, `ON DELETE CASCADE` - removed when the expense is deleted |
| `user_id` | `uuid` | FK -> `users.id`, no `ON DELETE` clause |
| `amount_owed` | `int` | Cents this user owes for the expense |

---

## Splitting logic

See [ADR-009](adr/009_money-as-cents-multi-payer-splits.md) for why amounts are integer cents and percentages are basis points.

`split_type` controls how the service layer computes `expense_shares`:

- **`equal`** — divided evenly; leftover cents from integer division go to the first N participants. All shares are identical before rounding, so recipient choice is arbitrary.
- **`exact`** — caller supplies each share directly; validated to sum to `amount`.
- **`percentage`** — caller supplies basis points (10000 = 100%); validated to sum to 10000. Each share is floor-divided to cents, then leftover cents go to the shares with the largest fractional remainder (largest remainder / Hamilton's method) — not to the largest shares. Example: a 90/5/5 split of 10 cents floors to `9/0/0` (1 cent left); the 90% share has remainder 0, so the leftover cent goes to a 5% share, giving `9/1/0`.

## Cascade behavior

| Event | Effect |
|---|---|
| Delete a group with no expenses | All `group_members` rows for that group are deleted (DB cascade) |
| Delete a group **with** expenses | **Blocked** — see note below |
| Delete an expense | Its `expense_payers` and `expense_shares` rows are deleted (DB cascade) |
| Delete a non-admin user with no expense history | Their `group_members` rows are deleted (DB cascade) |
| Delete a user who created/paid/owes on any expense | **Blocked** (`expenses.created_by`, `expense_payers.user_id`, `expense_shares.user_id` all default to `NO ACTION`) |
| Delete an admin user | **Blocked** (`ON DELETE RESTRICT` on `groups.admin_id`) - transfer ownership first |

**Group deletion with expense history — interim behavior**: deleting a group currently fails (translated to a `409 GroupHasExpensesError`, not a raw DB error - see `architecture.md`) whenever *any* expense record exists for the group, regardless of whether balances are actually settled. The intended long-term rule is to block only when there's a non-zero outstanding balance, which requires the debt/balance calculation service. Until that exists, this is a deliberately conservative placeholder rather than the final behavior.

---

## Migration history

| Revision | Description |
|---|---|
| `37ce98814dbb` | Add users table |
| `2279f4fea5a1` | Add groups and group_members tables |
| `46f7ffdd0564` | Add expenses, expense_payers, expense_shares tables |
