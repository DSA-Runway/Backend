# DSA Runway - Documentation

This is the full reference documentation for DSA Runway, written to make the
project reproducible: anyone should be able to install it, run it, understand
what every module does, what inputs it expects, and what outputs it produces.
For a quick start see `README.md`; for the complete file inventory and
checksums see `MANIFEST.md`.

---

## 1. What it does

DSA Runway turns a plain-text DSA topic into an interactive, frame-by-frame
visual lesson:

1. The **Content agent** produces a JSON storyboard: a lesson made of 4-8
   frames, each with a title, a stable concept name, an algorithm step, a
   "why this state is valid" note, 2-3 spoken narration sentences, and a
   visual state (pointers, highlights, notes).
2. The **Coder agent** turns that storyboard into **one complete matplotlib
   script** that draws every frame as a PNG (1280x720, dark theme) and writes
   a `narration.json` with the per-frame metadata.
3. The generated script is **executed in an isolated temp directory** with a
   wall-clock timeout. If it crashes, the traceback is fed back to the Coder
   agent and the fixed script is retried - up to three attempts total
   (self-repair loop).
4. A normalized **`manifest.json`** is assembled (frames paired with their
   PNGs and narration metadata).
5. The **Director** serves the lesson interactively: step forward/back, jump
   straight to a named concept, freeze an explanation on the visible frame.
6. A student question is **classified by the Doubt agent** as a
   clarification, a navigation request, or a content change. Clarifications
   are answered by the Explainer agent grounded in the exact visible state;
   content changes rebuild the lesson in the same session with the change
   folded into the topic.
7. The **Voice teacher** runs over a WebSocket: spoken questions are
   transcribed by the browser's speech recognition, answered by the same
   doubt pipeline, and the reply is read aloud by the browser's speech
   synthesis.

All of this is driven by a single-file web UI (`frontend/index.html`) served
by the FastAPI backend.

## 2. Installation

### 2.1 Python

- Python 3.10 or newer (developed and tested with 3.13).

### 2.2 Python dependencies

All packages are declared and pinned in `requirements.txt`:

```bash
pip install -r requirements.txt
```

Which installs: `fastapi`, `uvicorn[standard]`, `pydantic`, `google-genai`,
`matplotlib`, `numpy`, `python-dotenv` (see §10 for what each one does).

### 2.3 API key

A Google Gemini API key is required. Get one at
<https://aistudio.google.com/apikey>, then either export it or put it in a
`.env` file next to the project root (loaded automatically by
`python-dotenv`, see §3):

```bash
# Windows (PowerShell)
$env:GOOGLE_API_KEY="your_key_here"

# macOS / Linux
export GOOGLE_API_KEY=your_key_here
```

## 3. Environment configuration

| Variable            | Required | Default                 | Meaning                                                    |
|---------------------|----------|-------------------------|------------------------------------------------------------|
| `GOOGLE_API_KEY`    | yes      | -                       | Gemini API key. The agents raise immediately with a clear error if unset. |
| `GEMINI_MODEL`      | no       | `gemini-3.1-flash-lite` | Model used by every agent. Overridable because model names are retired every few months. |
| `SUPABASE_URL`      | no       | -                       | When set (together with the anon key) the frontend shows a sign-in gate and "My Lessons". Unset → anonymous guest mode. |
| `SUPABASE_ANON_KEY` | no       | -                       | Public anonymous key served to the frontend via `/config`. |
| `ALLOWED_ORIGINS`   | no       | `*`                     | Comma-separated CORS origins for split deployments.        |

The `database/` folder additionally holds a ready-to-run schema
(`schema.sql`) plus optional row-level-security policies (`policies.sql`) and
a diagnostic query library (`queries.sql`) for scaling the session store to a
hosted PostgreSQL instance; the app itself always persists to local SQLite
(see §6).

## 4. Usage

### 4.1 Running the server

```bash
python -m uvicorn app:app --host 127.0.0.1 --port 8000
# then open http://127.0.0.1:8000
```

`app.py` re-exports the FastAPI application from
`agent_libraries/api_server.py`, so both forms work:

```bash
python -m uvicorn agent_libraries.api_server:app --host 127.0.0.1 --port 8000
```

### 4.2 Running with Docker

```bash
docker build -t dsa-runway .
docker run -p 8000:8000 --env-file .env dsa-runway
```

### 4.3 The web UI

`frontend/index.html` (served at `/`) provides:

- **Sign-in gate** - Google sign-in when Supabase is configured, with a
  de-emphasised "continue without an account" guest path; otherwise the app
  starts directly in guest mode.
- **Topic input** with one-click example chips and a "Load existing" button.
- **Visual stage** - the current frame rendered with stable sizing.
- **Teacher notes** - the frame's explanation plus a "current state" chip
  list (pointers, highlights).
- **Playback controls** - previous / play (auto-advance every 2.4 s) / next /
  restart, with a progress bar.
- **Storyboard rail** - every frame as a clickable card.
- **Concept map** - one chip per concept; clicking jumps to that milestone
  frame.
- **Live guide** - shows what the teacher agent just decided.
- **Voice studio** - Start/Stop Voice (speech recognition in, speech
  synthesis out), "Explain Frame", a manual-navigation toggle, and "Explain
  this frame" on demand.
- **Ask-the-teacher chat** - typed doubts with the answer in the thread.
- **My Lessons** - saved lessons for the signed-in user, with resume and a
  regenerate banner when the frames of an old lesson are gone.

## 5. Expected inputs

| Input               | Where                 | Shape                                                                 |
|---------------------|-----------------------|-----------------------------------------------------------------------|
| Topic               | Topic input / `POST /generate` | Free text, e.g. `binary search`, `explain Dijkstra's algorithm`. Empty topics are rejected with 422. |
| Doubt / question    | Chat panel / `POST /ask` | Free text. The Doubt agent decides: clarification → answered; navigation → the stage moves; content change → rebuild. |
| Change request      | Any doubt phrasing    | e.g. "use input `[5, 2, 8]`", "make the target 38 and rebuild".        |
| Session id          | `X-Session-ID` header | UUID returned by `POST /session/create`; identifies the isolated lesson workspace. |

The topic text is dropped verbatim into the storyboard prompt; every agent is
instructed to return strict JSON with a fixed shape.

## 6. Expected outputs

### 6.1 Runtime lesson workspace

Everything generated for a session lands in
`agent_libraries/output/<session_id>/`:

```text
agent_libraries/output/<session_id>/
  manifest.json                       # the lesson (read back by the director)
  generated_viz.py                    # the final (repaired) rendering script
  frames/frame_001.png ... frame_N.png  # one PNG per storyboard frame
  frames/narration.json               # per-frame metadata written by the script
```

`manifest.json` schema (written by `build_manifest`, read back by
`build_from_manifest`):

```json
{
  "topic": "original topic text",
  "frames": [
    {
      "id": 0,
      "frame": "frame_001.png",
      "title": "frame title",
      "concept": "stable concept name",
      "algorithm_step": "step_1",
      "why": "why this visual state is valid",
      "narration": "2-3 spoken sentences",
      "visual_state": { "pointers": {}, "highlight": [], "notes": "" }
    }
  ],
  "total": 5
}
```

Regenerating a topic in the same session wipes the folder's previous frames
and manifest first, so stale frames never leak into the new lesson.

### 6.2 Session persistence

`agent_libraries/output/sessions.db` (SQLite) stores one row per session:
`session_id`, `user_id`, `topic`, `status`, `total_frames`,
`current_frame`, and the created/accessed/expiry timestamps. It powers
"My Lessons" and resume; the row survives restarts, while the frames of a
lesson are kept only for the session lifetime - a resume without frames
reports `needs_regenerate: true`.

### 6.3 Example lessons

`sample_lessons/` holds twelve pre-rendered example lessons (one folder per
topic slug) with frame PNGs, narration audio, subtitled video, and lesson
metadata - shipped as static review artifacts. See `MANIFEST.md` §4.3 for the
complete folder inventory.

## 7. Pipeline, stage by stage

`generate_lesson(topic, output_dir)` in `agent_libraries/main.py` executes
the stages in order. It runs inside a background job created by
`POST /generate`; progress is reported through the job queue at fixed
milestones (15% storyboard, 45% render, 85% director, 100% complete).

| # | Stage | Function | Failure handling |
|---|-------|----------|------------------|
| 1 | Workspace reset | stale `frames/`, `manifest.json`, `generated_viz.py` from a previous lesson are removed, so rebuilds never mix old frames into the new lesson | - |
| 2 | Storyboard | `content_agent.run(topic)` - one LLM call; response stripped of fences and parsed to JSON (4-8 frames, every `visual_state` carries `notes`) | Any failure aborts the job with the error surfaced via the job queue |
| 3 | Rendering code | `coder_agent.run(storyboard)` - one LLM call producing the complete matplotlib script; fences stripped; the prompt mandates defensive `.get()` access to storyboard fields | Same as above |
| 4 | Isolated render | `run_generated_code(code, output_dir)` - script written to a fresh temp dir, run as a subprocess (`MPLBACKEND=Agg`, 180 s timeout, cwd = temp dir so relative `frames/` writes stay contained), then PNGs are collected with a natural-number sort and copied into the session folder, along with `narration.json` | Non-zero exit / hang past 180 s each raise a descriptive `RuntimeError` |
| 5 | Self-repair | On a failed render, the traceback is sent to `coder_agent.repair(code, error)`, which returns the complete fixed script; the render retries - up to `MAX_RENDER_ATTEMPTS = 3` total | If repair itself cannot run, the original render error is re-raised; after the last attempt the job fails with the render error |
| 6 | Manifest | `build_manifest(frames_dir, topic, storyboard_frames)` - pairs the PNGs actually drawn with `narration.json` metadata (falling back to the storyboard); writes `manifest.json` | Always written after a successful render |
| 7 | Director | `director_agent.init_director(manifest_path, frames_dir, topic)` - builds the frame database and hands the session its director | Session becomes `ready`; job completes at 100% with the lesson overview |

## 8. Module reference

### `agent_libraries/llm.py` - direct Gemini wrapper

- **Purpose:** the only place that talks to the model.
- `MODEL` - `GEMINI_MODEL` env or `gemini-3.1-flash-lite`.
- `call_llm(prompt)` - creates the Gemini client with `GOOGLE_API_KEY`
  (raises a clear `RuntimeError` when unset) and returns the response text.
- `extract_json(text)` - strips markdown fences, parses the first `{`..last
  `}` as an object, falls back to the first element if the model returned a
  JSON array; raises `ValueError` when nothing parseable remains.

### `agent_libraries/agents.py` - the four agents

- **Purpose:** the intelligence of the pipeline, one class per role.
- `ContentAgent` (`run(topic)`) - storyboard prompt: strict JSON schema,
  4-8 frames, every `visual_state` must carry a `notes` string.
- `CoderAgent` (`run(storyboard)`, `repair(code, error)`) - rendering-script
  prompt: matplotlib + numpy + math only, `Agg` backend, 1280x720 dark theme,
  `frames/frame_001.png` naming, `narration.json` output, never `plt.show()`,
  defensive `.get()` access; the repair prompt embeds the failing script and
  the traceback and returns the complete fixed script. `_strip_code_fences()`
  is shared by both.
- `DoubtAgent` (`analyze(question, frame, topic)`) - classifies the intent as
  `clarification`, `navigation`, or `content_change` (rebuild/regenerate
  phrasings count as content change) and returns
  `{intent, requires_content_change, target_frame, change_request, reason}`;
  on any parse failure it degrades to `clarification`.
- `ExplainerAgent` (`explain(question, frame, topic)`) - 2-4 sentence
  grounded explanation that references the exact visible state.
- Module-level singletons: `content_agent`, `coder_agent`, `doubt_agent`,
  `explainer_agent`.

### `agent_libraries/main.py` - the pipeline

- **Purpose:** orchestrate every stage (§7); the only module that executes
  model-written code.
- **Safety model:** generated code never runs in-process - fresh temp dir,
  subprocess, `Agg` backend, 180 s timeout, contained cwd.
- `run_generated_code(code, output_dir)` - write, execute, collect frames
  and `narration.json`, persist the final script.
- `build_manifest(frames_dir, topic, storyboard_frames)` - normalized
  manifest; `narration.json` metadata wins over storyboard titles.
- `generate_lesson(topic, output_dir)` - workspace reset, storyboard, code,
  repair loop, manifest; returns the full lesson payload.
- Constants: `RENDER_TIMEOUT = 180`, `MAX_RENDER_ATTEMPTS = 3`.

### `agent_libraries/api_server.py` - FastAPI server

- **Purpose:** sessions, background jobs, playback, doubts, voice, static
  file serving. Inserts its own directory on `sys.path` so the package's
  flat imports work under uvicorn.
- CORS middleware (`ALLOWED_ORIGINS`), output layout helpers
  (`_get_session_output_dir` / `_get_session_frames_dir` /
  `_get_session_manifest_path`).
- `_run_generation_async(job_id, session_id, topic)` - job runner: progress
  milestones 15/45/85/100, runs the pipeline in a worker thread
  (`asyncio.to_thread`), stores the director on the session, persists the
  session row.
- `serve_frame()` - serves frame PNGs with a `realpath` containment check
  that refuses anything escaping the session's frames directory.
- `/config` - serves the sign-in configuration to the frontend.
- Endpoints: see §9.

### `agent_libraries/auth.py` - user context

- **Purpose:** lightweight identity for the API. Every request is treated as
  a guest (`AuthUser(user_id="guest-user")`); when Supabase sign-in is
  configured the frontend attaches a bearer token and `user_id` flows through
  the session store, enabling "My Lessons".
- `get_current_user`, `get_optional_user`, `verify_token`.

### `agent_libraries/session_manager.py` - session registry

- **Purpose:** in-memory session isolation with a sliding 24-hour TTL
  (`touch()` refreshes `expires_at` on every access).
- `Session` - director handle, topic, status (`created` / `generating` /
  `ready`), user id.
- `SessionManager` - thread-safe create / get / adopt / remove; the registry
  itself is process-local (a restart forgets active playback states).

### `agent_libraries/session_store.py` - SQLite persistence

- **Purpose:** saved-lesson rows that survive restarts, enabling "My Lessons"
  and resume.
- `DB_PATH` - `agent_libraries/output/sessions.db`.
- `upsert_session`, `get_session_row`, `list_sessions_for_user`,
  `delete_session`, `touch_session`; the table is created automatically on
  first import.

### `agent_libraries/job_manager.py` - background jobs

- **Purpose:** non-blocking generation with pollable progress.
- `JobStatus` - `pending` / `running` / `completed` / `failed`.
- `JobManager` - thread-safe `create_job` / `get_job` / `update_job`; jobs
  are process-local.

### `agent_libraries/director_agent.py` - the animation director

- **Purpose:** interactive playback and doubt routing over a loaded lesson.
- `DirectorState` - current index, playing flag, explanation-frozen and
  doubt-enabled flags, action history.
- `AnimationDirector.execute_action` - `NEXT`, `PREV`, `RESET`,
  `JUMP_FRAME` (by id), `JUMP` (by concept).
- `explain_current_and_freeze` - Explainer agent answers for the visible
  frame and enables doubt mode.
- `handle_doubt(question)` - Doubt agent intent routing: `navigation` moves
  the stage, `content_change` returns a rebuild request, everything else is
  answered grounded in the visible frame.
- `get_progress` / `get_lesson_overview`; `init_director(manifest_path,
  frames_dir, topic)`.

### `agent_libraries/frame_database.py` - frame index

- **Purpose:** the searchable lesson the director serves.
- `Frame` dataclass - id, image path, title, narration, concept, algorithm
  step, why, visual state, keywords.
- `FrameDatabase` - concept index (`index_by_concept`), `find_by_concept`
  (substring match), `search_frames` (keyword scoring).
- `build_from_manifest(manifest_path, frames_dir)` - reads the manifest;
  image paths are stored as bare filenames.

### `agent_libraries/voice_bridge.py` - the voice teacher

- **Purpose:** the `/voice/session` WebSocket protocol.
- On connect the server sends `{"type": "ready"}`.
- Client events: `sync_frame`, `explain_frame`, `text_doubt {question}`
  (spoken questions are transcribed by the browser and arrive here), and raw
  `audio` (not processed; answered with a guidance error).
- Server replies: `{"type": "teacher_text", "text", "frame"?}` - displayed in
  the chat/notes and spoken via the browser's speech synthesis - each
  followed by `{"type": "turn_complete"}` so the UI leaves its busy state.

### `agent_libraries/agent_contracts.py`, `tasks.py`, `interactive_tasks.py`, `lesson_memory.py`

- Typed Pydantic handoff models (`DoubtAnalysis`, `DirectorAction`,
  `ExplanationResult`), the generation task descriptions, the runtime routing
  descriptions, and an in-memory recent-event ring (50 entries) respectively.

### `frontend/index.html` - the page

- **Purpose:** the entire UI in one file - no build step, no framework.
- Same-origin API calls; session id + expiry in `localStorage` with
  automatic recovery when the backend restarts (a stale session transparently
  creates a new one); signed frame URLs with proactive token refresh.
- Voice wiring: WebSocket lifecycle, speech-recognition capture with
  mic-pause while the teacher speaks, speech-synthesis playback.

## 9. Web API reference

Base URL: `http://127.0.0.1:8000`. Unless noted, endpoints require the
`X-Session-ID` header.

| Endpoint | Method | Request | Response |
|----------|--------|---------|----------|
| `/` | GET | - | `index.html` |
| `/health` | GET | - | `{"status": "healthy", "mode": "dsa-runway"}` |
| `/config` | GET | - | `{"auth_enabled", "supabase_url", "supabase_anon_key"}` |
| `/session/create` | POST | - | `{"session_id", "expires_at", "ttl_hours"}` |
| `/session/info` | GET | - | session status, topic, expiry |
| `/session` | DELETE | - | deletes the session and its row |
| `/session/{id}/resume` | POST | - | lesson overview, or `{"needs_regenerate": true}` when frames are gone |
| `/session/{id}/claim` | POST | - | attaches the session to the signed-in user |
| `/user/sessions` | GET | - | saved lessons, newest first |
| `/generate` | POST | `{"topic": "..."}` | `{"job_id", "status", "message"}` (422 on empty topic) |
| `/job/{job_id}` | GET | - | `{"status": "running"\|"completed"\|"failed", "progress", "message", "result", "error"}` (404 on unknown id) |
| `/init` | POST | - | initializes the session from an existing manifest |
| `/lesson` | GET | - | topic, concepts, all frames |
| `/frame/current` | GET | - | `{"frame", "progress"}` |
| `/frame/next` / `/frame/prev` | POST | - | `{"frame", "progress"}` |
| `/frame/{frame_id}` | GET | - | jumps to the frame |
| `/jump/{concept}` | POST | - | jumps to the concept's milestone frame |
| `/concepts` | GET | - | concept → frame count map |
| `/ask` | POST | `{"question": "..."}` | `{"action", "reply", "frame", "progress"}`; content changes return `requires_rebuild: true` + `change_request` |
| `/explain/current` | POST | - | `{"explanation", "frame", "progress"}` and enables doubt mode |
| `/session/{id}/frame-token` | GET | - | demo frame-load token (`exp`, `sig`) |
| `/frames/{session_id}/{filename}` | GET | - | frame PNG; requests escaping the session frames directory are rejected with 404 |
| `/voice/session` | WS | query `?session_id=` | protocol in §8 |

## 10. Dependencies and why

| Dependency | Kind | Why it is needed |
|------------|------|------------------|
| `google-genai` | Python | The only external intelligence: storyboard, rendering code, doubt routing and explanations all call Gemini directly |
| `matplotlib` | Python | The generated rendering script imports it; ships in requirements so the environment is ready before any script runs |
| `numpy` | Python | Array/pointer visuals inside the generated scripts |
| `fastapi` + `pydantic` | Python | HTTP API + WebSocket with typed request bodies |
| `uvicorn[standard]` | Python | ASGI server |
| `python-dotenv` | Python | Optional `.env` loading for the API key |

No external system tools are required; the voice teacher uses capabilities
built into the browser (speech recognition and speech synthesis).

## 11. Known limitations & failure modes

- **Self-repair is bounded.** A render gets up to three attempts (initial +
  two repairs); a persistently broken script fails the job with the render
  error.
- **Sessions are process-local.** A restart forgets active playback states
  and the browser transparently starts a new session; saved-lesson rows
  survive in `sessions.db`, but resuming needs the frames to still exist,
  otherwise the UI shows the regenerate banner.
- **Guest-first identity.** Without Supabase configured every visitor is a
  guest and lessons are not associated with an account; the frame-load token
  is a demo value, sufficient for a local demo but not a security boundary.
- **Voice input needs Chromium.** Speech recognition
  (`SpeechRecognition`/`webkitSpeechRecognition`) is available in
  Chrome/Edge; other browsers fall back to raw microphone streaming, which
  the teacher answers with guidance to use a supported browser or type the
  doubt. Speech-synthesis voice quality varies by browser/OS.

## 12. Housekeeping & reproducibility

- Everything under `agent_libraries/output/` is runtime data. Session lesson
  folders and `sessions.db` are regenerable; deleting them loses saved
  lessons only.
- `agent_libraries/local_storage/` is a scratch directory; safe to delete.
- `sample_lessons/` is static review material and can be removed for a
  minimal distribution without affecting the app.
- `__pycache__/` is transient bytecode; safe to delete.
- When you change any source file, update `MANIFEST.md` (inventory rows +
  checksums) so the manifest stays truthful.
- Keep the `.env` file out of any distribution; the documentation never
  requires one - the API key can be set as a plain environment variable
  (§2.3).
