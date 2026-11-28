# DSA Runway - Project Manifest

A manifest file contains metadata for a group of accompanying files that are
part of a set or coherent unit: the identity of the project, the complete list
of constituent files, its dependencies, its entry points, and integrity
checksums. This document is that manifest for DSA Runway. For the full
reference documentation see `DOCUMENTATION.md`; for a quick start see
`README.md`.

---

## 1. Identity

| Field         | Value                                             |
|---------------|---------------------------------------------------|
| Name          | DSA Runway                                        |
| Version       | 0.1.0 (initial release)                           |
| Release date  | 2026-11-13                                        |
| Language      | Python 3.10+ (tested with 3.13) + vanilla JavaScript |
| Description   | Type a DSA topic, get an interactive frame-by-frame visual lesson. One agent designs the storyboard, a second writes the matplotlib rendering script, the script is executed in an isolated subprocess to draw one PNG per frame, and a director serves the frames back step by step with concept jumping, grounded doubt answering, in-lesson content rebuilds, and a voice teacher over a WebSocket. A single-file web UI runs the whole experience. |
| License       | TBD - must be chosen before public release        |

## 2. Entry points

| Entry point                                             | What it starts                                                            |
|---------------------------------------------------------|---------------------------------------------------------------------------|
| `python -m uvicorn app:app --host 127.0.0.1 --port 8000` | Web server + UI at `http://127.0.0.1:8000` (host/port overridable)         |
| `python -m uvicorn agent_libraries.api_server:app ...`   | Same server, addressing the package module directly                        |
| `docker build -t dsa-runway .` + `docker run -p 8000:8000 --env-file .env dsa-runway` | Container deployment exposing port 8000                       |

## 3. External dependencies

Declared and pinned in `requirements.txt`:

| Package          | Version  | Used by                              | Why                                              |
|------------------|----------|--------------------------------------|--------------------------------------------------|
| `python-dotenv`  | 1.2.2    | `llm.py`                             | Optional `.env` loading for the API key          |
| `fastapi`        | 0.137.2  | `api_server.py`, `auth.py`, `voice_bridge.py` | HTTP API, WebSocket, static page serving |
| `uvicorn[standard]` | 0.49.0 | launch command                      | ASGI server                                      |
| `pydantic`       | 2.12.5   | `api_server.py`, `auth.py`, `agent_contracts.py` | Typed request bodies and models |
| `google-genai`   | 2.9.0    | `llm.py`                             | Gemini calls (storyboard, rendering code, doubt routing, explanations) |
| `matplotlib`     | 3.11.0   | generated rendering scripts          | The LLM-written frame-rendering script draws with it |
| `numpy`          | 2.4.6    | generated rendering scripts          | Array/pointer visuals inside generated scripts   |

No system tools (ffmpeg, databases, message brokers) are required to run the
project.

Environment variables (see `.env.example`):

| Variable            | Required | Default                 | Read by                        |
|---------------------|----------|-------------------------|--------------------------------|
| `GOOGLE_API_KEY`    | yes      | -                       | `llm.py` (all agents)          |
| `GEMINI_MODEL`      | no       | `gemini-3.1-flash-lite` | `llm.py`                       |
| `SUPABASE_URL`      | no       | -                       | `api_server.py` (`/config`); enables the frontend sign-in gate |
| `SUPABASE_ANON_KEY` | no       | -                       | `api_server.py` (`/config`); enables the frontend sign-in gate |
| `ALLOWED_ORIGINS`   | no       | `*`                     | `api_server.py` CORS middleware |

## 4. File inventory

### 4.1 Source code

| File                                | Bytes   | Lines | Role                                                                     |
|-------------------------------------|---------|-------|--------------------------------------------------------------------------|
| `app.py`                            | 65      | 3     | ASGI entry point; re-exports the FastAPI app                              |
| `agent_libraries/llm.py`            | 1,614   | 62    | Direct Gemini wrapper: `call_llm`, robust JSON extraction                 |
| `agent_libraries/agents.py`         | 7,502   | 218   | The four agents: Content (storyboard), Coder (+ self-repair), Doubt (intent routing), Explainer |
| `agent_libraries/agent_contracts.py`| 790     | 27    | Pydantic contracts for agent handoffs                                     |
| `agent_libraries/main.py`           | 6,660   | 185   | The generation pipeline: isolated subprocess render with self-repair loop, manifest builder |
| `agent_libraries/api_server.py`     | 13,109  | 375   | FastAPI server: REST API, WebSocket bridge, session routing, job runner   |
| `agent_libraries/auth.py`           | 930     | 33    | User context + guest access                                               |
| `agent_libraries/session_manager.py`| 2,870   | 92    | In-memory session registry with sliding 24-hour TTL                       |
| `agent_libraries/session_store.py`  | 3,620   | 116   | SQLite persistence for saved lessons ("My Lessons" / resume)              |
| `agent_libraries/job_manager.py`    | 2,347   | 88    | Background job queue with 0-100% progress                                 |
| `agent_libraries/director_agent.py` | 5,425   | 143   | Animation director: playback actions, doubt routing, explanations         |
| `agent_libraries/frame_database.py` | 3,307   | 100   | In-memory frame index with concept lookup and keyword search              |
| `agent_libraries/voice_bridge.py`   | 3,875   | 106   | Voice teacher WebSocket protocol (ready / teacher_text / turn_complete)   |
| `agent_libraries/interactive_tasks.py` | 380  | 13    | Runtime routing task descriptions                                         |
| `agent_libraries/tasks.py`          | 507     | 16    | Generation task descriptions                                              |
| `agent_libraries/lesson_memory.py`  | 637     | 19    | Recent-event memory store                                                 |
| `agent_libraries/__init__.py`       | 35      | 1     | Package marker                                                            |
| `frontend/index.html`               | 115,946 | 2,866 | The single-page UI: auth gate, stage, playback, concept map, voice studio, doubt chat, My Lessons |
| `requirements.txt`                  | 138     | 7     | Pinned dependency declaration                                             |
| `Dockerfile`                        | 809     | 30    | Container image (python:3.13-slim, non-root user)                         |
| `.env.example`                      | 1,261   | 38    | Environment configuration template                                        |
| `.gitignore`                        | 186     | 14    | Ignore rules                                                              |

### 4.2 Documentation and database schema

| File                       | Bytes | Lines | Role                                |
|----------------------------|-------|-------|-------------------------------------|
| `README.md`                | 9,015 | 196   | Quick-start guide (setup, run, API map, capabilities) |
| `MANIFEST.md`              | -     | -     | This manifest                        |
| `DOCUMENTATION.md`         | -     | -     | Full reference documentation (installation, inputs/outputs, pipeline, module reference, API, failure modes) |
| `database/README.md`       | 2,333 | 48    | How to run the hosted-database schema and inspect data |
| `database/schema.sql`      | 1,181 | 24    | Table + index definition for `public.sessions` (hosted variant) |
| `database/policies.sql`    | 1,472 | 33    | Optional row-level-security policies |
| `database/queries.sql`     | 4,636 | 125   | Diagnostic query library             |

### 4.3 Example lessons - `sample_lessons/`

Twelve pre-rendered example lessons ship with the project, one folder per
topic slug (lowercase, non-alphanumeric runs replaced by `_`). These are
static review artifacts of the generation pipeline (frame PNGs, narration
audio, subtitled video, lesson metadata); the live app generates its own
lessons at runtime into `agent_libraries/output/<session_id>/`.

| Topic slug                             | Files | Size   |
|----------------------------------------|-------|--------|
| `binary_search`                        | 14    | 1.3 MB |
| `bubble_sort`                          | 14    | 1.1 MB |
| `depth_first_search`                   | 12    | 0.8 MB |
| `dijkstra_algorithm`                   | 9     | 1.3 MB |
| `explain_bfs_search_in_a_graphs`       | 14    | 1.2 MB |
| `explain_bfs_traversal_on_a_graph`     | 8     | 0.8 MB |
| `insertion_sort`                       | 9     | 1.1 MB |
| `linear_search`                        | 7     | 0.7 MB |
| `linked_list`                          | 12    | 0.9 MB |
| `next_greater_element_in_an_array`     | 12    | 1.0 MB |
| `queues`                               | 12    | 0.8 MB |
| `selection_sort`                       | 9     | 0.8 MB |

Folder counts: **12 example folders · 132 files · ~11.8 MB total.**

### 4.4 Excluded / transient

| Path                            | Why it is not part of the source set          |
|---------------------------------|-----------------------------------------------|
| `agent_libraries/output/`       | Runtime output: per-session lessons, `sessions.db` (regenerable) |
| `agent_libraries/local_storage/`| Empty runtime scratch directory               |
| `__pycache__/`                  | Python bytecode cache, regenerated on import  |
| `.env`                          | Local secrets - never distributed             |

## 5. Integrity checksums

SHA-256 over the source files, so any accidental modification is detectable:

```text
67608093dd89b6afc3b48e1ff53ffd223398d4d135a62907bc2c08faefbf0a2f  app.py
131a5549b5221d188129678542ae2c865400e2c9bffe38ebe72c0532185787a1  agent_libraries/__init__.py
643587f86977ebccf1a7496309ff4c4b8d024bc15f6bab83cde1569c48af7a83  agent_libraries/agent_contracts.py
0b8257143be78c25032d78b3a77111f8b48c402b76add01e2453be9c3359965b  agent_libraries/agents.py
16ea43e241076f707386b8272f0595a496ed53c6d2707dea845d0d243aba27b7  agent_libraries/api_server.py
28fcd5c3e81d1da34d719d09c102a14c9d5ba21b7f6758525288252f1f31b1be  agent_libraries/auth.py
755ca9ff26acf49e8a77284692acce33588e3d427afdd2807e8f3fdcac2dad57  agent_libraries/director_agent.py
f4b61dcfaaf9b2ea3a24490f1d1d5542edc64e0acab9e736fb66598920fbd05a  agent_libraries/frame_database.py
7a4ddee3606670c39f7fa87d67ad4526fea1c0ec90c0ec80212636db5bf578bc  agent_libraries/interactive_tasks.py
4c1e6cc329938768d359c89231285badd29f4eecc30350919228b35bdf4394a3  agent_libraries/job_manager.py
8d31aa5734bd64ac7b36adfe3ef293178d84f4d00a51f2715806053edfd443d2  agent_libraries/lesson_memory.py
b178579ec2f637bdbfc1661b0405acf0c2e9c4aa04070aaeeb976034296b2688  agent_libraries/llm.py
47391bd1e0ea8520aea9ec530f96a7a519d004024ef4595be9ec4a18d876cb81  agent_libraries/main.py
7d55234c0342d9a5ca98b72ad4d3eb8d63ff13bbe6f2999cbb462811be871f48  agent_libraries/session_manager.py
21770612ee99a0c6318da830917fe373d61de76e791511157562bc561f572ba3  agent_libraries/session_store.py
8e91164e1bc9878bd9c4fcc0c66f4a573ea58b4ddd550d832269a6b0e3bae5d5  agent_libraries/tasks.py
533e1162c57d1a7d84dc39d6f1907324e9b0f8c5b4c50a82ab5fc9555bc5f8b9  agent_libraries/voice_bridge.py
8a313a9227a1d536fb05c63c83296455d6dae6a7524e2d7c9cdea7ebaf4e4c25  frontend/index.html
1bd2c16a367ef11b00ccea4b0f28eb56f51ca1d94fb70b25a97cb928483e5daf  requirements.txt
b7da7218f99d11aaf44fbd2c4870b5b2235e333dbd9933450e88814f6b82740e  Dockerfile
602df82619895b3b843e8fa01cc70efcfe42b89b3174dcf7fe10e2672a71e74c  .env.example
3d204882c2278cc88b850e4dc28f69155efa86d27863c04e5a06fc082cbf5a23  .gitignore
```

Runtime output (`agent_libraries/output/`) and the example media under
`sample_lessons/` are intentionally **not** checksummed: they are generated
artifacts, not source.

## 6. Update procedure

When a source file changes: update its row in §4.1 and recompute its SHA-256
in §5. When the dependency list changes: update `requirements.txt` **and** §3
together. When the sample set changes: refresh the folder table in §4.3 and
the counts. When a new artifact type appears in the output layout: extend
§4.4 and `DOCUMENTATION.md` §6.
