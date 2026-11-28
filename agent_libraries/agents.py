"""DSA Runway Agent Definitions.

Provides lightweight, direct LLM-powered agents:
  - ContentAgent: Designs frame-by-frame algorithmic storyboards.
  - CoderAgent: Writes standalone Matplotlib visualization scripts.
  - DirectorAgent: Selects navigation actions for student queries.
  - DoubtAgent: Analyzes student doubts and detects content change requests.
  - ExplainerAgent: Provides grounded explanations tied to the visible frame.
"""

from typing import Any, Dict, List, Optional
from llm import call_llm, extract_json


def _strip_code_fences(code: str) -> str:
    """Remove markdown code fences if the LLM included them."""
    code = code.strip()
    if code.startswith("```"):
        lines = code.split("\n")
        if lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].startswith("```"):
            lines = lines[:-1]
        code = "\n".join(lines).strip()
    return code


class ContentAgent:
    """Agent that designs algorithmic storyboards."""

    ROLE = "Algorithm Instructor"

    PROMPT_TEMPLATE = """You are an expert DSA instructor.
Create a structured frame-by-frame lesson storyboard for this topic:

TOPIC: {topic}

Return ONLY valid JSON matching this schema:
{{
  "topic": "{topic}",
  "title": "short lesson title",
  "concept_summary": "1-2 sentence core intuition behind this algorithm",
  "frames": [
    {{
      "id": 0,
      "title": "frame title",
      "concept": "stable concept name (e.g. Initialization, Pivot Selection, Binary Split, Edge Relaxation)",
      "algorithm_step": "step_1",
      "why": "why this visual state or algorithmic action is valid",
      "narration": "2-3 spoken sentences explaining what this frame shows",
      "visual_state": {{
        "pointers": {{"left": 0, "right": 5}},
        "highlight": [2, 3],
        "notes": "comparing elements"
      }}
    }}
  ]
}}
Rules:
- Create 4 to 8 frames.
- Keep narration clear, friendly, and concise.
- Use exact values in visual_state.
- Every frame's visual_state must include a short "notes" string describing the on-screen action.
- No markdown fences, no conversational filler.
"""

    def run(self, topic: str) -> Dict[str, Any]:
        prompt = self.PROMPT_TEMPLATE.format(topic=topic)
        raw = call_llm(prompt)
        return extract_json(raw)


class CoderAgent:
    """Agent that writes Python Matplotlib visualization code."""

    ROLE = "Python Visualization Coder"

    PROMPT_TEMPLATE = """You are an expert visualization coder.
Given this lesson storyboard, write a complete, standalone Python Matplotlib script that renders all frames.

STORYBOARD:
{storyboard_json}

Script Rules:
- Complete runnable Python script using matplotlib.pyplot, numpy, and math only.
- Start with:
  import matplotlib
  matplotlib.use("Agg")
  import matplotlib.pyplot as plt
  import numpy as np
  import json, os
- Canvas: 1280x720 (figsize=(12.8, 7.2), dpi=100).
- Dark aesthetic: #101418 background, crisp high-contrast elements, bright accents (#5eead4, #7dd3fc, #fbbf24, #fb7185).
- Draw one figure per frame in the storyboard.
- Frame 1 saved as frames/frame_001.png, Frame 2 as frames/frame_002.png, etc.
- Also write frames/narration.json with metadata for every frame:
  [
    {{
      "frame": "frame_001.png",
      "title": "...",
      "concept": "...",
      "algorithm_step": "...",
      "why": "...",
      "narration": "...",
      "visual_state": {{...}}
    }}
  ]
- Call plt.close() after each savefig. Never call plt.show().
- Access storyboard fields defensively with .get() (e.g. frame.get("notes", "")) so missing optional metadata can never crash the script.
- Return ONLY the runnable Python code. No markdown fences.
"""

    def run(self, storyboard: Dict[str, Any]) -> str:
        import json
        sb_str = json.dumps(storyboard, indent=2)
        prompt = self.PROMPT_TEMPLATE.format(storyboard_json=sb_str)
        code = call_llm(prompt).strip()
        return _strip_code_fences(code)

    REPAIR_PROMPT_TEMPLATE = """You are an expert visualization coder.
The following Matplotlib script failed while rendering storyboard frames.

ERROR:
{error}

CURRENT SCRIPT:
{code}

Fix the bug so the script runs cleanly for every frame:
- Keep the exact same output contract (frames/frame_001.png ... and frames/narration.json).
- Access storyboard fields defensively with .get() (e.g. frame.get("notes", "")) so missing optional metadata never crashes.
- Return ONLY the complete fixed Python script. No markdown fences.
"""

    def repair(self, code: str, error: str) -> str:
        """Ask the coder agent to fix a script that failed during rendering."""
        prompt = self.REPAIR_PROMPT_TEMPLATE.format(error=error[:3000], code=code[:12000])
        fixed = call_llm(prompt).strip()
        return _strip_code_fences(fixed)


class DoubtAgent:
    """Agent that classifies student questions."""

    ROLE = "Doubt Analyst"

    PROMPT_TEMPLATE = """You are a DSA teaching assistant analyzing a student question.

LESSON TOPIC: {topic}
CURRENT FRAME: {current_frame}
STUDENT QUESTION: "{question}"

Categorize the student's intent:
1. "clarification": A question or confusion about the current step, reasoning, or visual elements.
2. "navigation": The student asks to move to another step or concept (e.g. "go back", "jump to base case").
3. "content_change": The student asks to change the example, array, input values, or constraints (e.g. "use input [5, 2, 8]"). Requests to "rebuild", "regenerate", or "make a change" also count as content_change.

Return ONLY JSON:
{{
  "intent": "clarification | navigation | content_change",
  "requires_content_change": false,
  "target_frame": null,
  "change_request": "",
  "reason": "short explanation"
}}
"""

    def analyze(self, question: str, current_frame: Dict, topic: str = "") -> Dict[str, Any]:
        import json
        prompt = self.PROMPT_TEMPLATE.format(
            topic=topic,
            current_frame=json.dumps(current_frame, indent=2) if current_frame else "(none)",
            question=question,
        )
        try:
            return extract_json(call_llm(prompt))
        except Exception:
            return {
                "intent": "clarification",
                "requires_content_change": False,
                "target_frame": None,
                "change_request": "",
                "reason": "default clarification",
            }


class ExplainerAgent:
    """Agent that provides grounded explanations for the visible frame."""

    ROLE = "Contextual DSA Explainer"

    PROMPT_TEMPLATE = """You are a patient DSA tutor explaining an interactive visual lesson.
The student has a question while viewing this specific frame:

LESSON TOPIC: {topic}
VISIBLE FRAME: {frame_json}
STUDENT QUESTION: "{question}"

Provide a concise, friendly, and grounded teaching explanation (2 to 4 sentences).
Reference the exact visual state, pointers, or values visible in the frame.
Speak directly to the student. No markdown headings.
"""

    def explain(self, question: str, frame: Dict, topic: str = "") -> str:
        import json
        prompt = self.PROMPT_TEMPLATE.format(
            topic=topic,
            frame_json=json.dumps(frame, indent=2) if frame else "(none)",
            question=question,
        )
        return call_llm(prompt).strip()


# Pre-instantiated agents for clean imports
content_agent = ContentAgent()
coder_agent = CoderAgent()
doubt_agent = DoubtAgent()
explainer_agent = ExplainerAgent()
