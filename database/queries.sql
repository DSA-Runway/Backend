-- ============================================================================
-- DSA Runway · Query Library
-- ============================================================================
-- Handy read/diagnostic queries. Run any single statement on its own.
-- Two kinds of data:
--   auth.users        -> everyone who logged in (managed by Supabase, automatic)
--   public.sessions   -> this app's per-lesson records (needs schema.sql first)
-- ============================================================================


-- ----------------------------------------------------------------------------
-- USERS (logged-in people)
-- ----------------------------------------------------------------------------

-- All logged-in users, most recent sign-in first.
select id,
       email,
       raw_user_meta_data->>'full_name' as name,
       raw_user_meta_data->>'avatar_url' as avatar,
       created_at,
       last_sign_in_at
from auth.users
order by last_sign_in_at desc nulls last;

-- How many users have ever logged in.
select count(*) as total_users from auth.users;

-- Users who signed in within the last 24 hours.
select email, last_sign_in_at
from auth.users
where last_sign_in_at > now() - interval '24 hours'
order by last_sign_in_at desc;

-- Look up one user by email.
select id, email, created_at, last_sign_in_at
from auth.users
where email = 'someone@example.com';


-- ----------------------------------------------------------------------------
-- SESSIONS (lessons)
-- ----------------------------------------------------------------------------

-- All sessions, most recently used first.
select session_id, user_id, topic, status,
       total_frames, current_frame,
       created_at, last_accessed, expires_at
from public.sessions
order by last_accessed desc;

-- Sessions joined with the owner's email (most useful overview).
select s.session_id,
       u.email,
       s.topic,
       s.status,
       s.current_frame || '/' || s.total_frames as progress,
       s.last_accessed,
       s.expires_at
from public.sessions s
left join auth.users u on u.id = s.user_id
order by s.last_accessed desc;

-- All lessons for one user (by email).
select s.topic, s.status, s.current_frame, s.total_frames, s.last_accessed
from public.sessions s
join auth.users u on u.id = s.user_id
where u.email = 'someone@example.com'
order by s.last_accessed desc;

-- How many lessons each user has.
select u.email, count(*) as lessons
from public.sessions s
join auth.users u on u.id = s.user_id
group by u.email
order by lessons desc;

-- Breakdown by status (created / generating / ready / failed / needs_regenerate).
select status, count(*)
from public.sessions
group by status
order by count(*) desc;

-- Sessions whose frames are likely gone (will show the Regenerate banner on resume).
select session_id, topic, status, last_accessed, expires_at
from public.sessions
where status = 'needs_regenerate'
   or expires_at < now()
order by last_accessed desc;


-- ----------------------------------------------------------------------------
-- ACTIVITY / HEALTH
-- ----------------------------------------------------------------------------

-- Lessons created per day.
select date_trunc('day', created_at)::date as day, count(*)
from public.sessions
group by 1
order by 1 desc;

-- Quick counts at a glance.
select
  (select count(*) from auth.users)                                   as users,
  (select count(*) from public.sessions)                              as sessions,
  (select count(*) from public.sessions where status = 'ready')       as ready,
  (select count(*) from public.sessions where expires_at < now())     as expired;


-- ----------------------------------------------------------------------------
-- MAINTENANCE (mutating - read the comment before running)
-- ----------------------------------------------------------------------------

-- Delete expired session rows (the app also rmtree's frames on its own TTL,
-- but rows can linger if the server was down at expiry time). Safe to run.
-- delete from public.sessions where expires_at < now();

-- Delete one specific session row.
-- delete from public.sessions where session_id = '00000000-0000-0000-0000-000000000000';

-- Delete ALL sessions for one user (does not delete the user).
-- delete from public.sessions
-- where user_id = (select id from auth.users where email = 'someone@example.com');

-- Wipe the whole table (DANGER - removes all saved lessons for everyone).
-- truncate table public.sessions;
