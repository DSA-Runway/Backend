-- ============================================================================
-- DSA Runway · Row Level Security (OPTIONAL - defense-in-depth)
-- ============================================================================
-- The backend connects via SUPABASE_DB_URL as the `postgres` role, which
-- BYPASSES RLS entirely. Ownership is already enforced in application code
-- (every /user/... and resume endpoint checks row.user_id == current user).
--
-- These policies are therefore NOT required for the app to work. Enable them
-- only as a safety net in case anything ever queries this table with an anon
-- or user JWT (e.g. PostgREST / the Supabase client from the browser).
--
-- Run AFTER schema.sql.
-- ============================================================================

alter table public.sessions enable row level security;

-- A user may read only their own sessions.
create policy "owner read"
    on public.sessions
    for select
    using (auth.uid() = user_id);

-- A user may insert/update/delete only their own sessions.
create policy "owner modify"
    on public.sessions
    for all
    using (auth.uid() = user_id)
    with check (auth.uid() = user_id);

-- To DISABLE again (if it gets in the way during development):
--   drop policy if exists "owner read"   on public.sessions;
--   drop policy if exists "owner modify" on public.sessions;
--   alter table public.sessions disable row level security;
