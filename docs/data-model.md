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

  users ||--o{ groups : "admins"
  users ||--o{ group_members : "belongs to"
  groups ||--o{ group_members : "has"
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

## Cascade behavior

| Event | Effect |
|---|---|
| Delete a group | All `group_members` rows for that group are deleted (DB cascade) |
| Delete a non-admin user | Their `group_members` rows are deleted (DB cascade) |
| Delete an admin user | **Blocked** (`ON DELETE RESTRICT` on `groups.admin_id`) - transfer ownership first |

---

## Migration history

| Revision | Description |
|---|---|
| `37ce98814dbb` | Add users table |
| `2279f4fea5a1` | Add groups and group_members tables |
