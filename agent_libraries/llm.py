"""LLM wrapper using Google GenAI.

Lightweight, direct LLM communication.
"""

import json
import os
import re
from typing import Any, Dict
from dotenv import load_dotenv

load_dotenv()

MODEL = os.getenv("GEMINI_MODEL", "gemini-3.1-flash-lite")


def call_llm(prompt: str) -> str:
    """Execute a simple, direct Gemini API call."""
    from google import genai

    api_key = os.getenv("GOOGLE_API_KEY")
    if not api_key:
        raise RuntimeError("GOOGLE_API_KEY environment variable is not set.")

    client = genai.Client(api_key=api_key)
    response = client.models.generate_content(
        model=MODEL,
        contents=prompt,
    )
    return response.text or ""


def extract_json(text: str) -> Dict[str, Any]:
    """Robustly extract JSON dictionary from model output."""
    text = text.strip()

    # Strip markdown code fences if present
    fence = re.search(r"```(?:json)?\s*(.*?)```", text, re.DOTALL)
    if fence:
        text = fence.group(1).strip()

    start = text.find("{")
    end = text.rfind("}")

    if start != -1 and end != -1 and end > start:
        try:
            return json.loads(text[start:end + 1])
        except Exception:
            pass

    # If enclosed in a list
    l_start = text.find("[")
    l_end = text.rfind("]")
    if l_start != -1 and l_end > l_start:
        try:
            data = json.loads(text[l_start:l_end + 1])
            if isinstance(data, list) and len(data) > 0 and isinstance(data[0], dict):
                return data[0]
        except Exception:
            pass

    raise ValueError("Could not parse JSON from model response.")
