"""DSA Runway Animation Director Controller.

Manages interactive playback, frame navigation, and doubt handling.
"""

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from agents import doubt_agent, explainer_agent
from frame_database import Frame, FrameDatabase, build_from_manifest


@dataclass
class DirectorState:
    current_idx: int = 0
    is_playing: bool = False
    explanation_frozen: bool = False
    doubt_enabled: bool = False
    history: List[Dict[str, Any]] = field(default_factory=list)


class AnimationDirector:
    def __init__(self, frame_db: FrameDatabase, topic: str = ""):
        self.frame_db = frame_db
        self.topic = topic
        self.state = DirectorState()

    def get_current_frame(self) -> Optional[Frame]:
        if not self.frame_db.frames:
            return None
        idx = max(0, min(self.state.current_idx, len(self.frame_db.frames) - 1))
        return self.frame_db.frames[idx]

    def get_progress(self) -> Dict[str, Any]:
        total = len(self.frame_db.frames)
        current = self.state.current_idx
        pct = int(((current + 1) / total) * 100) if total > 0 else 0
        return {
            "current_frame": current,
            "total_frames": total,
            "percentage": pct,
            "explanation_frozen": self.state.explanation_frozen,
            "doubt_enabled": self.state.doubt_enabled,
        }

    def execute_action(self, action_dict: Dict[str, Any]) -> Optional[Frame]:
        action = action_dict.get("action", "STAY")
        total = len(self.frame_db.frames)
        if total == 0:
            return None

        if action == "NEXT":
            if self.state.current_idx < total - 1:
                self.state.current_idx += 1
        elif action == "PREV":
            if self.state.current_idx > 0:
                self.state.current_idx -= 1
        elif action == "RESET":
            self.state.current_idx = 0
        elif action == "JUMP_FRAME":
            target = action_dict.get("frame_id", 0)
            if 0 <= target < total:
                self.state.current_idx = target
        elif action == "JUMP":
            target_concept = action_dict.get("target", "")
            found = self.frame_db.find_by_concept(target_concept)
            if found:
                self.state.current_idx = found.id

        self.state.history.append({"action": action, "frame": self.state.current_idx})
        return self.get_current_frame()

    def explain_current_and_freeze(self) -> Dict[str, Any]:
        frame = self.get_current_frame()
        self.state.explanation_frozen = True
        self.state.doubt_enabled = True

        explanation = explainer_agent.explain(
            question="Please explain what is happening in this step.",
            frame=frame.to_dict() if frame else {},
            topic=self.topic,
        )

        return {
            "explanation": explanation,
            "frame": frame.to_dict() if frame else {},
            "progress": self.get_progress(),
        }

    def handle_doubt(self, question: str) -> Dict[str, Any]:
        frame = self.get_current_frame()
        frame_dict = frame.to_dict() if frame else {}

        # 1. Analyze doubt intent
        analysis = doubt_agent.analyze(question, frame_dict, topic=self.topic)
        intent = analysis.get("intent", "clarification")

        # 2. Handle navigation intent
        if intent == "navigation":
            target = analysis.get("target_frame")
            if target is not None and 0 <= target < len(self.frame_db.frames):
                self.state.current_idx = target
            return {
                "action": "JUMP_FRAME",
                "target_frame": self.state.current_idx,
                "reply": analysis.get("reason", f"Navigating to step {self.state.current_idx + 1}."),
                "frame": self.get_current_frame().to_dict(),
                "progress": self.get_progress(),
            }

        # 3. Handle content change / modification
        if analysis.get("requires_content_change") or intent == "content_change":
            return {
                "action": "REGENERATE_CONTENT",
                "requires_rebuild": True,
                "reply": "You requested a change to the example or inputs. Rebuilding the visual lesson now...",
                "change_request": analysis.get("change_request", question),
                "frame": frame_dict,
                "progress": self.get_progress(),
            }

        # 4. Clarification: explain grounded in visible frame
        explanation = explainer_agent.explain(question, frame_dict, topic=self.topic)
        return {
            "action": "STAY",
            "reply": explanation,
            "frame": frame_dict,
            "progress": self.get_progress(),
        }

    def get_lesson_overview(self) -> Dict[str, Any]:
        return {
            "topic": self.topic,
            "total_frames": len(self.frame_db.frames),
            "concepts": {c: len(ids) for c, ids in self.frame_db.index_by_concept.items()},
            "frames": [f.to_dict() for f in self.frame_db.frames],
        }


def init_director(manifest_path: str, frames_dir: str, topic: str = "") -> AnimationDirector:
    """Initialize an AnimationDirector from manifest and frames directory."""
    db = build_from_manifest(manifest_path, frames_dir)
    return AnimationDirector(db, topic=topic)
