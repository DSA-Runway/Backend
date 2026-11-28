"""DSA Runway Voice Bridge.

Text-based voice teacher over the /voice/session WebSocket:
  - The frontend transcribes spoken questions with the browser's speech
    recognition and sends them as `text_doubt` events.
  - Replies are returned as `teacher_text` events and spoken aloud by the
    browser's built-in speech synthesis on the frontend.
  - Every reply is followed by `turn_complete` so the UI leaves its
    "thinking" state.
"""

import json
from fastapi import WebSocket
from starlette.websockets import WebSocketDisconnect


class GeminiVoiceSession:
    def __init__(self, websocket: WebSocket, director):
        self.websocket = websocket
        self.director = director

    async def _send(self, payload: dict):
        try:
            await self.websocket.send_json(payload)
        except Exception:
            pass

    async def run(self):
        await self.websocket.accept()
        await self._send({"type": "ready", "message": "Voice teacher ready"})

        try:
            while True:
                data = await self.websocket.receive_text()
                try:
                    event = json.loads(data)
                except ValueError:
                    continue

                try:
                    await self._handle_event(event)
                except Exception as exc:
                    await self._send({"type": "error", "message": f"Voice teacher error: {exc}"})
                    await self._send({"type": "turn_complete"})
        except WebSocketDisconnect:
            pass

    async def _handle_event(self, event: dict):
        event_type = event.get("type")

        if event_type == "sync_frame":
            frame = self.director.get_current_frame()
            await self._send(
                {
                    "type": "teacher_text",
                    "text": frame.narration if frame else "No frame available.",
                    "frame_id": frame.id if frame else 0,
                }
            )
            await self._send({"type": "turn_complete"})

        elif event_type == "explain_frame":
            result = self.director.explain_current_and_freeze()
            await self._send(
                {
                    "type": "teacher_text",
                    "text": result.get("explanation") or "Here is what this step shows.",
                    "frame": {
                        "frame": result.get("frame", {}),
                        "progress": result.get("progress"),
                    },
                }
            )
            await self._send({"type": "turn_complete"})

        elif event_type == "text_doubt":
            question = (event.get("question") or "").strip()
            if not question:
                return
            result = self.director.handle_doubt(question)
            reply = {
                "type": "teacher_text",
                "text": result.get("reply") or "Here is the explanation for this frame.",
            }
            # Navigation answers move the stage to the target frame.
            if result.get("action") == "JUMP_FRAME":
                reply["frame"] = {
                    "frame": result.get("frame", {}),
                    "progress": result.get("progress"),
                }
            await self._send(reply)
            await self._send({"type": "turn_complete"})

        elif event_type == "audio":
            # Raw microphone PCM is not processed here: spoken
            # questions are transcribed by the browser and arrive as
            # text_doubt events instead.
            await self._send(
                {
                    "type": "error",
                    "message": "Voice questions need browser speech recognition (Chrome/Edge). Alternatively, type your doubt in the chat.",
                }
            )

        elif event_type == "audio_end":
            return
