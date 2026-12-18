# Data model

```mermaid
erDiagram
  users {
    uuid id PK
    string email
    string username
    text hashed_password
    bool is_active
    timestamptz created_at
  }
  groups {
    uuid id PK
    string name
    uuid admin_id FK
    uuid invite_token
    timestamptz created_at
  }
  group_members {
    uuid group_id FK
    uuid user_id FK
    timestamptz joined_at
  }
  expenses {
    uuid id PK
    uuid group_id FK
    string description
    int amount
    string currency
    enum split_type
    uuid created_by FK
    timestamptz created_at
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
  payments {
    uuid id PK
    uuid group_id FK
    uuid from_user FK
    uuid to_user FK
    int amount
    string currency
    uuid created_by FK
    timestamptz created_at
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
  groups ||--o{ payments : "has"
  users ||--o{ payments : "sends"
  users ||--o{ payments : "receives"
```

IDs are UUIDv7, generated in Python. Timestamps are set by the application, with a
database default as fallback.

## Notes

- **Money** is integer cents in every column; percentages are basis points
  ([ADR-006](adr/006_money-as-cents-multi-payer-splits.md)).
- **`expenses.currency`** is three uppercase letters. Input is uppercased, so `chf` and
  `CHF` are the same currency. Codes are not checked against ISO 4217.
- **`users.is_active`**: users are never hard-deleted. Inactive users cannot log in or be
  added to new expenses, but their memberships and balances remain
  ([ADR-002](adr/002_soft-delete-users.md)).
- **`groups.invite_token`**: anyone holding it can join; the admin can regenerate it
  ([ADR-003](adr/003_invite-link-over-email.md)).
- **`expense_shares`** is what balances read. Once written, a share no longer records
  which split type produced it.
- **`payments`**: records a repayment between two members. It's a separate table rather than
  a kind of expense, so the expense list keeps meaning "what was spent".

## Write rules

Rules every write satisfies, and where each is enforced.

| Rule | Enforced in |
|---|---|
| Payers sum to `amount`, and shares sum to `amount` | Service |
| Every payer and participant is an active member of the group | Service |
| A user appears at most once among an expense's payers, and at most once among its shares | API schema |
| `amount > 0`, `amount_paid > 0`, `amount_owed >= 0` | API schema |
| Payment sender and receiver are different active members of the group | Service; "different" also a DB CHECK |
| Payment `amount > 0` | API schema and DB CHECK |
| Only the creator or the group admin can delete an expense or payment | Service |

## Splitting logic

`split_type` only affects how shares are computed at creation:

- **`equal`**: divided evenly; leftover cents from integer division go to the first
  participants in request order.
- **`exact`**: the caller supplies each share in cents.
- **`percentage`**: the caller supplies basis points, which must sum to 10000. Each share
  is floored to cents, then leftover cents go to the shares with the largest rounding
  remainder, not the largest shares. A 90/5/5 split of 10 cents floors to `9/0/0`; the
  90% share has remainder 0, so the leftover cent goes to a 5% share: `9/1/0`.

## Derived data

Balances, settlements and pairwise debts have no tables. They are computed on read from `expense_payers`,
`expense_shares` and `payments`, separately per currency ([ADR-007](adr/007_per-currency-balances.md)):

- **Net balance**: `sum(amount_paid) - sum(amount_owed) + sum(sent) - sum(received)` per user.
  Positive means the user is owed money.
- **Settlement plan** (`/settlement`): repeatedly matches the largest creditor with the
  largest debtor, minimizing the number of transfers.
- **Pairwise debts** (`/debts`): attributes each share back to the payers who fronted it, proportionally,
  nets each pair into one direction, then cancels debts that form a loop.
  A fully settled group therefore shows no debts.

Both views give every user the same net position; they differ in which transfers they
propose ([ADR-008](adr/008_two-balance-views.md)). Users with no expense or payment activity are
absent from balances rather than listed at zero.

## Cascade behavior

| Event | Effect |
|---|---|
| Delete a group with settled balances | Its members, expenses, payers, shares and payments are deleted (DB cascade) |
| Delete a group with unsettled balances | Blocked by the application with 409 ([ADR-009](adr/009_cascade-expenses-on-group-delete.md)) |
| Delete an expense | Its payers and shares are deleted (DB cascade) |
| Hard-delete a user who admins a group or appears in an expense or payment | Blocked by the database |
| Hard-delete any other user | Their memberships are deleted (DB cascade) |

The application never hard-deletes users, so the last two rows only matter for raw SQL,
migrations and future code.
