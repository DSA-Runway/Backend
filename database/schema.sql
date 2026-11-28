-- ============================================================================
-- DSA Runway · Schema
-- ============================================================================
-- Creates the per-user session metadata table used by "My Lessons" / resume.
-- Matches the columns written by agent_libraries/session_store.py.
--
-- Safe to re-run: uses IF NOT EXISTS.
-- ============================================================================

create table if not exists public.sessions (
    session_id    uuid primary key,
    user_id       uuid null references auth.users (id) on delete cascade,
    topic         text,
    status        text not null default 'created',   -- created | generating | ready | failed | needs_regenerate
    total_frames  integer not null default 0,
    current_frame integer not null default 0,
    created_at    timestamptz not null default now(),
    last_accessed timestamptz not null default now(),
    expires_at    timestamptz not null
);

-- Fast lookup of a user's lessons, most-recently-used first.
create index if not exists sessions_user_lastacc_idx
    on public.sessions (user_id, last_accessed desc);
