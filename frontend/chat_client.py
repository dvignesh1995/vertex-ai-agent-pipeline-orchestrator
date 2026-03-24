"""HTTP client for communicating with the ADK backend API."""

import os
import json
import requests


class AgentClient:
    """Client to interact with the ADK backend REST API."""

    def __init__(self):
        self.base_url = os.environ.get("BACKEND_URL", "http://localhost:8000")

    def create_session(self, user_id: str = "default_user") -> str:
        """Create a new agent session. Returns session_id."""
        resp = requests.post(
            f"{self.base_url}/sessions",
            params={"user_id": user_id},
            timeout=30,
        )
        resp.raise_for_status()
        return resp.json()["session_id"]

    def send_message(self, session_id: str, user_id: str, message: str) -> str:
        """Send a message and get the full response."""
        resp = requests.post(
            f"{self.base_url}/chat",
            params={
                "session_id": session_id,
                "user_id": user_id,
                "message": message,
            },
            timeout=120,
        )
        resp.raise_for_status()
        return resp.json()["response"]

    def send_message_stream(self, session_id: str, user_id: str, message: str):
        """Send a message and yield response chunks via SSE.

        Yields text chunks as they arrive from the backend.
        """
        resp = requests.post(
            f"{self.base_url}/chat/stream",
            params={
                "session_id": session_id,
                "user_id": user_id,
                "message": message,
            },
            stream=True,
            timeout=120,
        )
        resp.raise_for_status()

        for line in resp.iter_lines(decode_unicode=True):
            if not line:
                continue
            if line.startswith("data: "):
                data = line[6:]
                if data == "[DONE]":
                    break
                try:
                    chunk = json.loads(data)
                    if "text" in chunk:
                        yield chunk["text"]
                except json.JSONDecodeError:
                    continue

    def health_check(self) -> bool:
        """Check if the backend is reachable."""
        try:
            resp = requests.get(f"{self.base_url}/health", timeout=5)
            return resp.status_code == 200
        except requests.ConnectionError:
            return False
