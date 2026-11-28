"""Searchable in-memory frame database."""

import json
import os
import re
from dataclasses import asdict, dataclass, field
from typing import Any, Dict, List, Optional


@dataclass
class Frame:
    id: int
    image_path: str
    title: str
    narration: str
    concept: str
    algorithm_step: str
    why: str = ""
    action: str = "display"
    visual_state: Dict[str, Any] = field(default_factory=dict)
    array_state: Dict[str, Any] = field(default_factory=dict)
    teacher_prompt: str = ""
    keywords: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


class FrameDatabase:
    def __init__(self, frames_dir: str):
        self.frames_dir = frames_dir
        self.frames: List[Frame] = []
        self.index_by_concept: Dict[str, List[int]] = {}

    def add_frame(self, frame: Frame):
        self.frames.append(frame)
        if frame.concept:
            norm = frame.concept.strip().lower()
            if norm not in self.index_by_concept:
                self.index_by_concept[norm] = []
            self.index_by_concept[norm].append(frame.id)

    def get_by_id(self, frame_id: int) -> Optional[Frame]:
        for f in self.frames:
            if f.id == frame_id:
                return f
        return None

    def find_by_concept(self, concept_query: str) -> Optional[Frame]:
        q = concept_query.strip().lower()
        for concept, ids in self.index_by_concept.items():
            if q in concept or concept in q:
                return self.get_by_id(ids[0])
        return None

    def search_frames(self, query: str, limit: int = 3) -> List[Frame]:
        tokens = [t.lower() for t in re.findall(r"[a-z0-9]+", query)]
        if not tokens:
            return self.frames[:limit]

        scored = []
        for f in self.frames:
            haystack = f"{f.title} {f.concept} {f.narration} {f.why}".lower()
            score = sum(1 for t in tokens if t in haystack)
            if score > 0:
                scored.append((score, f))

        scored.sort(key=lambda x: x[0], reverse=True)
        return [item[1] for item in scored[:limit]]


def build_from_manifest(manifest_path: str, frames_dir: str) -> FrameDatabase:
    """Build and populate a FrameDatabase from manifest.json."""
    db = FrameDatabase(frames_dir)

    if not os.path.exists(manifest_path):
        return db

    with open(manifest_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    for item in data.get("frames", []):
        frame_file = item.get("frame") or item.get("image") or f"frame_{item.get('id', 0) + 1}.png"
        # Bare filename: the frontend serves frames via /frames/<session>/<name>,
        # and API responses must not leak server filesystem paths.
        image_path = os.path.basename(frame_file)

        frame = Frame(
            id=item.get("id", 0),
            image_path=image_path,
            title=item.get("title", f"Step {item.get('id', 0) + 1}"),
            narration=item.get("narration", ""),
            concept=item.get("concept", ""),
            algorithm_step=item.get("algorithm_step", f"step_{item.get('id', 0) + 1}"),
            why=item.get("why", ""),
            visual_state=item.get("visual_state", {}),
        )
        db.add_frame(frame)

    return db
