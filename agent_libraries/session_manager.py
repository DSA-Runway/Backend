"""DSA Runway Session Manager.

Lightweight, in-memory session management with UUIDs and thread safety.
"""

import uuid
from datetime import datetime, timedelta
from typing import Dict, Optional
import threading


class Session:
    def __init__(self, session_id: str, ttl_hours: int = 24):
        self.session_id = session_id
        self.ttl_hours = ttl_hours
        self.created_at = datetime.now()
        self.last_accessed = datetime.now()
        self.expires_at = datetime.now() + timedelta(hours=ttl_hours)
        self.director = None
        self.topic: Optional[str] = None
        self.status: str = "created"
        self.output_dir: Optional[str] = None
        self.user_id: Optional[str] = None

    def touch(self):
        now = datetime.now()
        self.last_accessed = now
        self.expires_at = now + timedelta(hours=self.ttl_hours)

    def is_expired(self) -> bool:
        return datetime.now() > self.expires_at

    def to_dict(self) -> dict:
        return {
            "session_id": self.session_id,
            "created_at": self.created_at.isoformat(),
            "last_accessed": self.last_accessed.isoformat(),
            "expires_at": self.expires_at.isoformat(),
            "topic": self.topic,
            "status": self.status,
            "user_id": self.user_id,
            "has_director": self.director is not None,
        }


class SessionManager:
    def __init__(self, ttl_hours: int = 24):
        self.sessions: Dict[str, Session] = {}
        self.ttl_hours = ttl_hours
        self._lock = threading.Lock()

    def create_session(self) -> Session:
        session_id = str(uuid.uuid4())
        with self._lock:
            session = Session(session_id, self.ttl_hours)
            self.sessions[session_id] = session
        return session

    def get_session(self, session_id: str) -> Optional[Session]:
        with self._lock:
            session = self.sessions.get(session_id)
            if session:
                session.touch()
            return session

    def adopt_session(self, session_id: str, expires_at: Optional[datetime] = None) -> Session:
        with self._lock:
            existing = self.sessions.get(session_id)
            if existing:
                existing.touch()
                return existing
            session = Session(session_id, self.ttl_hours)
            if expires_at:
                session.expires_at = expires_at
            self.sessions[session_id] = session
            return session

    def remove_session(self, session_id: str) -> bool:
        with self._lock:
            if session_id in self.sessions:
                del self.sessions[session_id]
                return True
            return False

    def start_cleanup_task(self):
        pass

    def stop_cleanup_task(self):
        pass


session_manager = SessionManager(ttl_hours=24)
