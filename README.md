# DSA Runway

An interactive visual teaching system for Data Structures and Algorithms with frame-by-frame lesson generation, Matplotlib rendering, contextual doubt handling, and real-time voice sessions.

---

## 1. Project Architecture

```text
DSA Runway/
├── app.py                         # ASGI entry point for FastAPI
├── Dockerfile                     # Container deployment specification
├── requirements.txt               # Package dependencies (FastAPI, Google GenAI, Matplotlib, NumPy)
├── .env.example                   # Environment configuration template
├── README.md                      # Project documentation and guide
├── .gitignore                     # Git ignore rules
├── agent_libraries/               # Modular system core
│   ├── __init__.py                # Package initializer
│   ├── api_server.py              # FastAPI server, REST API, WebSocket bridge, session routing
│   ├── agents.py                  # Direct LLM agents (Content, Coder, Director, Doubt, Explainer)
│   ├── agent_contracts.py         # Pydantic data models for structured agent handoffs
│   ├── director_agent.py          # AnimationDirector controller (state, navigation, doubt resolution)
│   ├── frame_database.py          # Searchable in-memory token index over lesson frames
│   ├── interactive_tasks.py       # Prompt templates for doubt routing and explanations
│   ├── job_manager.py             # Asynchronous background job queue (0-100% progress tracking)
│   ├── lesson_memory.py           # Memory store for recent events and context continuity
│   ├── llm.py                     # Direct Gemini LLM integration (google-genai SDK)
│   ├── main.py                    # Lesson generation pipeline with code execution & self-repair loop
│   ├── session_manager.py         # Session isolation manager with sliding 24-hr expiration
│   ├── session_store.py           # Session persistence store (SQLite-backed)
│   ├── tasks.py                   # Generation task definitions
│   ├── auth.py                    # Guest and token authentication handler
│   └── voice_bridge.py            # Voice teacher WebSocket bridge (text-based)
├── database/                      # Relational schema and queries
│   ├── schema.sql                 # Session and frame tables
│   ├── policies.sql               # Security policies (Row Level Security)
│   ├── queries.sql                # Diagnostic and monitoring queries
│   └── README.md                  # Database documentation
└── frontend/
    └── index.html                 # Single-page web UI (visual stage, controls, concept pills, chat)
```

---

## 2. Quick Start

### Installation

Ensure Python 3.10+ is installed, then install dependencies:

```bash
pip install -r requirements.txt
```

### Environment Configuration

Copy the template file to `.env`:

```bash
cp .env.example .env
```

Set your Google Gemini API key in `.env`:

```env
GOOGLE_API_KEY="your_gemini_api_key_here"
```

Alternatively, export it directly in your terminal:

```bash
# Windows (PowerShell)
$env:GOOGLE_API_KEY="your_gemini_api_key"

# Linux / macOS
export GOOGLE_API_KEY="your_gemini_api_key"
```

#### Environment Variables Reference

| Variable | Requirement | Description | Default |
| :--- | :--- | :--- | :--- |
| `GOOGLE_API_KEY` | **Required** | Google Gemini API key for storyboard and visual code generation | None (must be provided) |
| `GEMINI_MODEL` | Optional | Google Gemini model identifier for generation tasks | `gemini-3.1-flash-lite` |
| `SUPABASE_URL` | Optional | Supabase project URL (enables user authentication in frontend) | None (runs in guest mode) |
| `SUPABASE_ANON_KEY` | Optional | Supabase anonymous public key for frontend client initialization | None (runs in guest mode) |
| `SUPABASE_DB_URL` | Optional | PostgreSQL connection string for remote session persistence | None (uses local SQLite database) |
| `ALLOWED_ORIGINS` | Optional | Comma-separated allowed CORS origins for split deployment | `*` (allows all origins) |

---

### Running the Server

Start the API and web UI server using Uvicorn:

```bash
python -m uvicorn agent_libraries.api_server:app --host 127.0.0.1 --port 8000
```
or via the root ASGI wrapper:
```bash
python -m uvicorn app:app --host 127.0.0.1 --port 8000
```

Open your browser at **`http://127.0.0.1:8000/`**.

---

### Running with Docker

Build and run the container locally:

```bash
# Build the Docker image
docker build -t dsa-runway .

# Run the container exposing port 8000
docker run -p 8000:8000 --env-file .env dsa-runway
```

---

## 3. Core Capabilities & Pipeline

1. **Algorithmic Storyboard Generation (`ContentAgent`)**:
   - Analyzes any DSA problem or topic.
   - Generates a frame-by-frame storyboard with structured steps, core intuition, invariant milestones, visual state definitions, and narration.

2. **Automated Matplotlib Code Generation (`CoderAgent`)**:
   - Transforms storyboard specifications into standalone Python visualization scripts.
   - Generates high-contrast visual frames depicting arrays, pointers, trees, matrices, and graphs.

3. **Execution & Self-Repair Loop (`main.py`)**:
   - Executes generated visualization scripts in an isolated subprocess.
   - Captures errors and provides dynamic feedback to the coder agent to self-heal script issues without user intervention.

4. **In-Memory Frame Database (`frame_database.py`)**:
   - Indexes generated frames with keyword and concept tags.
   - Supports fast seeking, concept-based navigation, and contextual frame extraction.

5. **Interactive Playback & Doubt Handling (`director_agent.py`)**:
   - Manages playback position, seeking, step-by-step navigation, and doubt classification.
   - Differentiates between clarifications, navigation requests, and what-if content mutations.
   - Automatically plans revisions and triggers dynamic rebuilds if the user changes the algorithmic example.

6. **Asynchronous Background Queue (`job_manager.py`)**:
   - Non-blocking job execution for lesson generation.
   - Provides real-time progress reporting (0% to 100%) through generation milestones.

7. **Multi-User Session Isolation (`session_manager.py`)**:
   - Sliding 24-hour expiration per user session.
   - Ensures distinct users do not interfere with each other's lessons or playback states.

8. **Voice Teacher (`voice_bridge.py`)**:
   - Real-time doubt sessions over the `/voice/session` WebSocket.
   - Spoken questions are transcribed by the browser's built-in speech recognition, and the teacher's replies are read aloud via the browser's speech synthesis (text-based).

---

## 4. API Endpoints

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/` | Serves the single-page frontend web interface |
| `POST` | `/generate` | Starts asynchronous lesson generation for a DSA topic |
| `GET` | `/job/{job_id}` | Polls progress and status for an active generation job |
| `POST` | `/session/create` | Initializes a new user session |
| `GET` | `/session/info` | Retrieves session status, topic, and frame progress |
| `GET` | `/lesson` | Retrieves current lesson overview and concept metadata |
| `GET` | `/frame/current` | Gets active frame details, visual state, and narration |
| `GET` | `/frame/{frame_id}` | Navigates directly to a specific frame ID |
| `POST` | `/frame/next` | Advances to the next frame |
| `POST` | `/frame/prev` | Rewinds to the previous frame |
| `POST` | `/jump/{concept}` | Seeks directly to the milestone frame for a concept |
| `GET` | `/concepts` | Returns concept-to-frame mapping for the active lesson |
| `POST` | `/ask` | Submits a doubt or question for grounded explanation |
| `POST` | `/explain/current` | Requests an on-demand explanation for the visible frame |
| `GET` | `/frames/{session_id}/{filename}` | Serves rendered Matplotlib PNG frames |
| `GET` | `/config` | Returns auth status and client configuration |
| `GET` | `/health` | Server health and operational mode status |
| `WS` | `/voice/session` | WebSocket connection for real-time voice interactions |

---

## 5. Database & Persistence

The project supports two persistence modes:

- **Local SQLite (Default):**
  Uses Python's built-in `sqlite3` to store user sessions and lesson states in `agent_libraries/output/sessions.db`. Requires zero external configuration.

- **Supabase PostgreSQL (Optional):**
  When configured with `SUPABASE_DB_URL`, sessions persist to a hosted database using the schema defined in `database/schema.sql`.
  - `database/schema.sql`: Table structure and indexes for `public.sessions`.
  - `database/policies.sql`: Row Level Security policies for data isolation.
  - `database/queries.sql`: Pre-built queries for health monitoring and diagnostics.
  - `database/README.md`: Instructions for setting up and querying the database.
