"""Persistent lesson memory store."""

import json
import os
from typing import Any, Dict, List, Optional


class LessonMemoryStore:
    def __init__(self, path: Optional[str] = None):
        self.path = path or os.path.join(os.path.dirname(__file__), "output", "lesson_memory.json")
        self.events: List[Dict[str, Any]] = []

    def record_event(self, event_type: str, details: Dict[str, Any]):
        self.events.append({"type": event_type, "details": details})
        if len(self.events) > 50:
            self.events = self.events[-50:]

    def get_summary(self) -> str:
        return f"Recent events: {len(self.events)}"
