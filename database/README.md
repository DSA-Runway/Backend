# Database

SQL for DSA Runway. Keep these here so you can run them
straight from your editor's DB client.

## Files

| File | When to run | What it does |
|------|-------------|--------------|
| `schema.sql` | **Once** per project (and after schema changes) | Creates `public.sessions` (per-user lesson metadata for "My Lessons" / resume). Safe to re-run. |
| `policies.sql` | Optional, after `schema.sql` | Row Level Security policies. **Not required** - the backend bypasses RLS and enforces ownership in code. Enable as defense-in-depth. |
| `queries.sql` | Anytime | Library of ready-to-run read/diagnostic queries (see users, see lessons, counts, maintenance). Run one statement at a time. |

## Setup order

1. Run `schema.sql` once (creates the table).
2. (Optional) run `policies.sql`.
3. Use `queries.sql` to inspect data whenever you want.

## Connecting your editor to the database

Use the **same connection string** the backend uses - `SUPABASE_DB_URL` from your
`.env` (the transaction pooler, port `6543`, `sslmode=require`). In Supabase:
**Project Settings → Database → Connection string → "Transaction pooler"**.

- **VS Code**: SQLTools or the "PostgreSQL" extension → new connection → paste the
  host/port/db/user/password from the connection string, SSL = require.
- **JetBrains (DataGrip/PyCharm)**: Database tool window → `+` → PostgreSQL → fill in
  the same fields, enable SSL.
- **CLI**: `psql "<SUPABASE_DB_URL>"`

> The connection string contains your DB password - it lives only in `.env`
> (gitignored). Do **not** paste it into these files.

## Two data sources to know

- **`auth.users`** - everyone who logged in via Google. Managed automatically by
  Supabase; exists without any setup here.
- **`public.sessions`** - this app's lesson records, linked to `auth.users.id`.
  Created by `schema.sql`; written by `agent_libraries/session_store.py`.

## Notes

- The backend connects as the `postgres` role and treats every write as best-effort
  (a DB error is logged and swallowed, never breaking lesson generation/navigation).
- Anonymous (logged-out) sessions are **not** written here - only logged-in users'.
- If you change `schema.sql`, also update the columns written in
  `agent_libraries/session_store.py` so they stay in sync.
