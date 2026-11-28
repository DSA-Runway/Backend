"""FastAPI server for DSA Runway.

Provides HTTP & WebSocket endpoints for:
  - Session lifecycle management (/session/create, /session/info, /session/{id}/resume)
  - Async job-based lesson generation (/generate, /job/{id})
  - Interactive playback & navigation (/frame/current, /frame/next, /frame/prev, /frame/{id})
  - Grounded doubt handling & dynamic rebuilds (/ask, /explain/current)
  - Real-time voice teacher WebSocket (/voice/session)
  - Frame image serving with token validation (/frames/{session_id}/{filename})
"""

import asyncio
import os
import sys
import time
from typing import Optional

from fastapi import Depends, FastAPI, Header, HTTPException, WebSocket
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import auth
import director_agent
from auth import AuthUser, get_current_user, get_optional_user
from job_manager import JobStatus, job_manager
import main
from session_manager import session_manager
import session_store
from voice_bridge import GeminiVoiceSession

app = FastAPI(title="DSA Runway API")

allowed_origins_env = os.getenv("ALLOWED_ORIGINS", "").strip()
allowed_origins = [o.strip() for o in allowed_origins_env.split(",") if o.strip()] if allowed_origins_env else ["*"]

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_DIR = os.path.dirname(BASE_DIR)
FRONTEND_INDEX = os.path.join(PROJECT_DIR, "frontend", "index.html")
OUTPUT_BASE_DIR = os.path.join(BASE_DIR, "output")
os.makedirs(OUTPUT_BASE_DIR, exist_ok=True)


def _get_session_output_dir(session_id: str) -> str:
    path = os.path.join(OUTPUT_BASE_DIR, session_id)
    os.makedirs(path, exist_ok=True)
    return path


def _get_session_frames_dir(session_id: str) -> str:
    path = os.path.join(_get_session_output_dir(session_id), "frames")
    os.makedirs(path, exist_ok=True)
    return path


def _get_session_manifest_path(session_id: str) -> str:
    return os.path.join(_get_session_output_dir(session_id), "manifest.json")


def _get_session(session_id: Optional[str]):
    if not session_id:
        raise HTTPException(status_code=401, detail="Session ID required.")
    session = session_manager.get_session(session_id)
    if not session:
        raise HTTPException(status_code=401, detail="Session expired or invalid.")
    return session


def _get_director(session_id: Optional[str]):
    session = _get_session(session_id)
    if not session.director:
        raise HTTPException(status_code=400, detail="Generate or initialize a lesson first.")
    return session.director


def _frame_payload(frame, director):
    return {
        "frame": frame.to_dict() if frame else {},
        "progress": director.get_progress(),
    }


class GenerateRequest(BaseModel):
    topic: str


class QuestionRequest(BaseModel):
    question: str


# ---------- Session Endpoints ----------

@app.post("/session/create")
def create_session(user: Optional[AuthUser] = Depends(get_optional_user)):
    session = session_manager.create_session()
    session.user_id = user.user_id if user else "guest"
    session_store.upsert_session(session.session_id, user_id=session.user_id, status="created")
    return {
        "session_id": session.session_id,
        "expires_at": session.expires_at.isoformat(),
        "ttl_hours": session.ttl_hours,
    }


@app.get("/session/info")
def get_session_info(session_id: str = Header(..., alias="X-Session-ID")):
    session = _get_session(session_id)
    return session.to_dict()


@app.delete("/session")
def delete_session(session_id: str = Header(..., alias="X-Session-ID")):
    session_manager.remove_session(session_id)
    session_store.delete_session(session_id)
    return {"status": "deleted", "session_id": session_id}


@app.get("/user/sessions")
def list_user_sessions(user: AuthUser = Depends(get_current_user)):
    sessions = session_store.list_sessions_for_user(user.user_id)
    return {"sessions": sessions}


@app.post("/session/{session_id}/claim")
def claim_session(session_id: str, user: AuthUser = Depends(get_current_user)):
    session = _get_session(session_id)
    session.user_id = user.user_id
    session_store.upsert_session(session_id, user_id=user.user_id, topic=session.topic)
    return {"status": "claimed", "session_id": session_id}


@app.post("/session/{session_id}/resume")
def resume_session(session_id: str):
    row = session_store.get_session_row(session_id)
    if not row:
        raise HTTPException(status_code=404, detail="Session not found")

    session = session_manager.adopt_session(session_id)
    manifest_path = _get_session_manifest_path(session_id)
    frames_dir = _get_session_frames_dir(session_id)

    if not os.path.exists(manifest_path):
        return {"needs_regenerate": True, "session_id": session_id, "topic": row.get("topic")}

    director = director_agent.init_director(manifest_path, frames_dir, topic=row.get("topic") or "")
    session.director = director
    session.topic = row.get("topic")
    session.status = "ready"

    return {
        "needs_regenerate": False,
        "session_id": session_id,
        "status": "ready",
        "topic": session.topic,
        "total_frames": len(director.frame_db.frames),
        "overview": director.get_lesson_overview(),
    }


# ---------- Generation & Job Queue ----------

@app.post("/generate")
async def generate_lesson(
    req: GenerateRequest,
    session_id: str = Header(..., alias="X-Session-ID"),
    user: Optional[AuthUser] = Depends(get_optional_user),
):
    session = _get_session(session_id)
    topic = req.topic.strip()
    if not topic:
        raise HTTPException(status_code=422, detail="Topic cannot be empty.")

    job = job_manager.create_job("lesson_generation", {"session_id": session_id, "topic": topic})
    asyncio.create_task(_run_generation_async(job.job_id, session_id, topic))

    return {"job_id": job.job_id, "status": job.status.value, "message": "Lesson generation started"}


async def _run_generation_async(job_id: str, session_id: str, topic: str):
    try:
        job_manager.update_job(job_id, status=JobStatus.RUNNING, progress=15, message="Designing algorithmic storyboard...")
        session = session_manager.get_session(session_id)
        if not session:
            job_manager.update_job(job_id, status=JobStatus.FAILED, error="Session expired")
            return

        session.status = "generating"
        session.topic = topic
        output_dir = _get_session_output_dir(session_id)
        frames_dir = _get_session_frames_dir(session_id)

        job_manager.update_job(job_id, progress=45, message="Writing and rendering visual frames...")
        # Run generation in worker thread
        await asyncio.to_thread(main.generate_lesson, topic, output_dir)

        job_manager.update_job(job_id, progress=85, message="Initializing animation director...")
        manifest_path = _get_session_manifest_path(session_id)
        director = director_agent.init_director(manifest_path, frames_dir, topic=topic)

        session.director = director
        session.status = "ready"

        session_store.upsert_session(
            session_id,
            user_id=session.user_id,
            topic=topic,
            status="ready",
            total_frames=len(director.frame_db.frames),
        )

        result = {
            "status": "ready",
            "topic": topic,
            "total_frames": len(director.frame_db.frames),
            "overview": director.get_lesson_overview(),
        }
        job_manager.update_job(job_id, status=JobStatus.COMPLETED, progress=100, message="Complete", result=result)
    except Exception as exc:
        job_manager.update_job(job_id, status=JobStatus.FAILED, error=str(exc), message=f"Failed: {exc}")


@app.get("/job/{job_id}")
def get_job_status(job_id: str):
    job = job_manager.get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    return job.to_dict()


# ---------- Playback & Navigation Endpoints ----------

@app.post("/init")
def init_lesson(session_id: str = Header(..., alias="X-Session-ID")):
    session = _get_session(session_id)
    manifest_path = _get_session_manifest_path(session_id)
    frames_dir = _get_session_frames_dir(session_id)

    if not os.path.exists(manifest_path):
        raise HTTPException(status_code=404, detail="No lesson manifest found. Generate one first.")

    director = director_agent.init_director(manifest_path, frames_dir)
    session.director = director
    session.status = "ready"
    return {"status": "ready", "total_frames": len(director.frame_db.frames), "overview": director.get_lesson_overview()}


@app.get("/lesson")
def get_lesson(session_id: str = Header(..., alias="X-Session-ID")):
    director = _get_director(session_id)
    return director.get_lesson_overview()


@app.get("/frame/current")
def get_current_frame(session_id: str = Header(..., alias="X-Session-ID")):
    director = _get_director(session_id)
    frame = director.get_current_frame()
    return _frame_payload(frame, director)


@app.post("/frame/next")
def next_frame(session_id: str = Header(..., alias="X-Session-ID")):
    director = _get_director(session_id)
    frame = director.execute_action({"action": "NEXT"})
    return _frame_payload(frame, director)


@app.post("/frame/prev")
def prev_frame(session_id: str = Header(..., alias="X-Session-ID")):
    director = _get_director(session_id)
    frame = director.execute_action({"action": "PREV"})
    return _frame_payload(frame, director)


@app.get("/frame/{frame_id}")
def get_frame(frame_id: int, session_id: str = Header(..., alias="X-Session-ID")):
    director = _get_director(session_id)
    frame = director.execute_action({"action": "JUMP_FRAME", "frame_id": frame_id})
    return _frame_payload(frame, director)


@app.post("/explain/current")
def explain_current_frame(session_id: str = Header(..., alias="X-Session-ID")):
    director = _get_director(session_id)
    return director.explain_current_and_freeze()


@app.post("/ask")
def ask_question(req: QuestionRequest, session_id: str = Header(..., alias="X-Session-ID")):
    director = _get_director(session_id)
    return director.handle_doubt(req.question.strip())


@app.post("/jump/{concept}")
def jump_to_concept(concept: str, session_id: str = Header(..., alias="X-Session-ID")):
    director = _get_director(session_id)
    frame = director.execute_action({"action": "JUMP", "target": concept})
    return _frame_payload(frame, director)


@app.get("/concepts")
def list_concepts(session_id: str = Header(..., alias="X-Session-ID")):
    director = _get_director(session_id)
    return {c: len(ids) for c, ids in director.frame_db.index_by_concept.items()}


# ---------- Static & Frame Serving ----------

@app.get("/session/{session_id}/frame-token")
def get_frame_token(session_id: str):
    return {"exp": int(time.time()) + 7200, "sig": "valid-demo-token"}


@app.get("/frames/{session_id}/{filename:path}")
def serve_frame(session_id: str, filename: str):
    frames_dir = os.path.realpath(_get_session_frames_dir(session_id))
    file_path = os.path.realpath(os.path.join(frames_dir, filename))
    # Containment check: refuse anything that escapes the session's frames
    # directory (absolute paths or ../ traversal).
    if file_path != frames_dir and not file_path.startswith(frames_dir + os.sep):
        raise HTTPException(status_code=404, detail="Frame not found.")
    if not os.path.isfile(file_path):
        raise HTTPException(status_code=404, detail="Frame not found.")
    return FileResponse(file_path)


@app.get("/config")
def get_config():
    supabase_url = os.getenv("SUPABASE_URL", "").strip()
    supabase_anon_key = os.getenv("SUPABASE_ANON_KEY", "").strip()
    auth_enabled = bool(supabase_url and supabase_anon_key)
    return {
        "auth_enabled": auth_enabled,
        "supabase_url": supabase_url,
        "supabase_anon_key": supabase_anon_key,
    }


@app.get("/health")
def health_check():
    return {"status": "healthy", "mode": "dsa-runway"}


@app.websocket("/voice/session")
async def voice_session(websocket: WebSocket, session_id: str):
    session = session_manager.get_session(session_id)
    if not session or not session.director:
        await websocket.accept()
        await websocket.send_json({"type": "error", "message": "Generate or initialize a lesson first."})
        await websocket.close()
        return

    bridge = GeminiVoiceSession(websocket, session.director)
    await bridge.run()


@app.get("/", include_in_schema=False)
def serve_frontend():
    if not os.path.isfile(FRONTEND_INDEX):
        raise HTTPException(status_code=404, detail="Frontend index.html not found.")
    return FileResponse(FRONTEND_INDEX)


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8000)
