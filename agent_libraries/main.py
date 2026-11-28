"""DSA Runway Lesson Generation Pipeline.

Coordinates the agents to generate a frame-by-frame visual lesson:
1. content_agent generates the storyboard JSON.
2. coder_agent writes the Matplotlib visualization script.
3. Subprocess execution renders PNG frames and narration.json. A failed
   render is fed back to the coder agent for self-repair, up to
   MAX_RENDER_ATTEMPTS.
4. build_manifest creates the normalized manifest.json.
"""

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from typing import Any, Dict, List, Optional

from agents import content_agent, coder_agent

RENDER_TIMEOUT = 180
MAX_RENDER_ATTEMPTS = 3  # initial attempt + 2 self-repair rounds


def _frame_sort_key(path: str):
    match = re.search(r"(\d+)", path)
    return int(match.group(1)) if match else 0


def run_generated_code(code: str, output_dir: str) -> Dict[str, Any]:
    """Execute Matplotlib code safely inside a temporary directory."""
    frames_dir = os.path.join(output_dir, "frames")
    os.makedirs(frames_dir, exist_ok=True)

    with tempfile.TemporaryDirectory(prefix="render_") as tmp_dir:
        script_path = os.path.join(tmp_dir, "generated_viz.py")
        with open(script_path, "w", encoding="utf-8") as f:
            f.write(code)

        env = dict(os.environ)
        env["MPLBACKEND"] = "Agg"

        try:
            proc = subprocess.run(
                [sys.executable, script_path],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                cwd=tmp_dir,
                env=env,
                timeout=RENDER_TIMEOUT,
            )
        except subprocess.TimeoutExpired:
            raise RuntimeError(f"Visualization script timed out after {RENDER_TIMEOUT}s.")

        if proc.returncode != 0:
            err = proc.stderr or proc.stdout or "Execution error"
            raise RuntimeError(f"Visualization script failed:\n{err}")

        # Copy rendered PNGs
        temp_frames_dir = os.path.join(tmp_dir, "frames")
        if os.path.exists(temp_frames_dir):
            for item in sorted(os.listdir(temp_frames_dir), key=_frame_sort_key):
                if item.endswith(".png"):
                    shutil.copy2(os.path.join(temp_frames_dir, item), os.path.join(frames_dir, item))

            # Copy narration.json if written by script
            narration_src = os.path.join(temp_frames_dir, "narration.json")
            if os.path.exists(narration_src):
                shutil.copy2(narration_src, os.path.join(frames_dir, "narration.json"))

        # Save code
        code_path = os.path.join(output_dir, "generated_viz.py")
        with open(code_path, "w", encoding="utf-8") as f:
            f.write(code)

    return {"frames_dir": frames_dir, "code_path": code_path}


def build_manifest(frames_dir: str, topic: str = "", storyboard_frames: Optional[List[Dict]] = None) -> str:
    """Build normalized manifest.json from rendered frames and storyboard metadata."""
    narration_path = os.path.join(frames_dir, "narration.json")
    narration_data = []

    if os.path.exists(narration_path):
        try:
            with open(narration_path, "r", encoding="utf-8") as f:
                narration_data = json.load(f)
        except Exception:
            pass

    if not narration_data and storyboard_frames:
        narration_data = storyboard_frames

    png_files = sorted(
        [f for f in os.listdir(frames_dir) if f.endswith(".png")],
        key=_frame_sort_key,
    )

    frames = []
    for idx, png in enumerate(png_files):
        meta = narration_data[idx] if idx < len(narration_data) else {}
        frames.append(
            {
                "id": idx,
                "frame": png,
                "title": meta.get("title", f"Step {idx + 1}"),
                "concept": meta.get("concept", ""),
                "algorithm_step": meta.get("algorithm_step", f"step_{idx + 1}"),
                "why": meta.get("why", ""),
                "narration": meta.get("narration", f"Step {idx + 1} of the algorithm."),
                "visual_state": meta.get("visual_state", {}),
            }
        )

    manifest = {
        "topic": topic,
        "frames": frames,
        "total": len(frames),
    }

    manifest_path = os.path.join(os.path.dirname(frames_dir), "manifest.json")
    with open(manifest_path, "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2)

    return manifest_path


def generate_lesson(topic: str, output_dir: Optional[str] = None) -> Dict[str, Any]:
    """Execute the end-to-end lesson generation pipeline."""
    if output_dir is None:
        base_dir = os.path.dirname(os.path.abspath(__file__))
        output_dir = os.path.join(base_dir, "output")
    os.makedirs(output_dir, exist_ok=True)

    # Remove artifacts of any previous lesson in this session: in-session
    # rebuilds re-render into the same directory, and stale frames would
    # otherwise leak into the new manifest.
    frames_dir = os.path.join(output_dir, "frames")
    if os.path.isdir(frames_dir):
        shutil.rmtree(frames_dir)
    for stale_name in ("manifest.json", "generated_viz.py"):
        stale_path = os.path.join(output_dir, stale_name)
        if os.path.exists(stale_path):
            os.remove(stale_path)

    # 1. Content Agent designs the storyboard
    storyboard = content_agent.run(topic)
    sb_frames = storyboard.get("frames", [])

    # 2. Coder Agent writes Matplotlib code, with a self-repair loop: a failed
    #    render is fed back to the coder agent to fix, up to MAX_RENDER_ATTEMPTS.
    code = coder_agent.run(storyboard)
    render_result = None
    for attempt in range(1, MAX_RENDER_ATTEMPTS + 1):
        try:
            render_result = run_generated_code(code, output_dir)
            break
        except RuntimeError as exc:
            if attempt == MAX_RENDER_ATTEMPTS:
                raise
            try:
                code = coder_agent.repair(code, str(exc))
            except Exception as repair_exc:
                raise RuntimeError(f"Render failed and repair could not run: {repair_exc}") from exc

    frames_dir = render_result["frames_dir"]

    # 3. Build manifest
    manifest_path = build_manifest(frames_dir, topic=topic, storyboard_frames=sb_frames)

    with open(manifest_path, "r", encoding="utf-8") as f:
        manifest = json.load(f)

    return {
        "status": "ready",
        "topic": topic,
        "frames_dir": frames_dir,
        "manifest_path": manifest_path,
        "manifest": manifest,
        "total_frames": manifest.get("total", 0),
    }
