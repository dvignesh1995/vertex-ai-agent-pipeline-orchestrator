"""FastAPI backend serving the ADK discount orchestrator agent."""

import os
import sys

from dotenv import load_dotenv

load_dotenv()

# Add project root to path so pipeline/discount_agent imports work
project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types as genai_types

from discount_agent.agent import root_agent

# Session service: in-memory for local, DB for production
SESSION_DB_URL = os.environ.get("SESSION_DB_URL", "")

if SESSION_DB_URL and SESSION_DB_URL.startswith("postgresql"):
    from google.adk.sessions import DatabaseSessionService
    session_service = DatabaseSessionService(db_url=SESSION_DB_URL)
else:
    session_service = InMemorySessionService()

APP_NAME = "discount_orchestrator"

runner = Runner(
    agent=root_agent,
    app_name=APP_NAME,
    session_service=session_service,
)

app = FastAPI(title="ADK Discount Orchestrator API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
async def health():
    return {"status": "ok"}


@app.post("/sessions")
async def create_session(user_id: str = "default_user"):
    """Create a new agent session."""
    session = await session_service.create_session(
        app_name=APP_NAME,
        user_id=user_id,
    )
    return {"session_id": session.id, "user_id": user_id}


@app.post("/chat")
async def chat(session_id: str, user_id: str, message: str):
    """Send a message to the agent and get the response."""
    import traceback

    content = genai_types.Content(
        role="user",
        parts=[genai_types.Part.from_text(text=message)],
    )

    import asyncio

    max_retries = 3
    for attempt in range(max_retries):
        try:
            response_parts = []
            async for event in runner.run_async(
                user_id=user_id,
                session_id=session_id,
                new_message=content,
            ):
                if event.content and event.content.parts:
                    for part in event.content.parts:
                        if part.text:
                            response_parts.append(part.text)

            return {
                "response": "\n".join(response_parts),
                "session_id": session_id,
            }
        except Exception as e:
            error_str = str(e)
            print(f"Error in chat (attempt {attempt + 1}): {e}")
            if "429" in error_str or "RESOURCE_EXHAUSTED" in error_str:
                if attempt < max_retries - 1:
                    wait = 2 ** (attempt + 1)
                    print(f"Rate limited. Retrying in {wait}s...")
                    await asyncio.sleep(wait)
                    continue
            traceback.print_exc()
            from fastapi.responses import JSONResponse
            return JSONResponse(
                status_code=429 if "429" in error_str else 500,
                content={"error": error_str, "session_id": session_id},
            )


@app.post("/chat/stream")
async def chat_stream(session_id: str, user_id: str, message: str):
    """Send a message and stream the response via SSE."""
    from fastapi.responses import StreamingResponse
    import json

    content = genai_types.Content(
        role="user",
        parts=[genai_types.Part.from_text(text=message)],
    )

    async def event_generator():
        async for event in runner.run_async(
            user_id=user_id,
            session_id=session_id,
            new_message=content,
        ):
            if event.content and event.content.parts:
                for part in event.content.parts:
                    if part.text:
                        data = json.dumps({"text": part.text})
                        yield f"data: {data}\n\n"
        yield "data: [DONE]\n\n"

    return StreamingResponse(event_generator(), media_type="text/event-stream")


if __name__ == "__main__":
    import uvicorn
    port = int(os.environ.get("PORT", "8000"))
    uvicorn.run(app, host="0.0.0.0", port=port)
