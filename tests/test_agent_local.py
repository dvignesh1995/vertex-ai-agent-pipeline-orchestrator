"""Integration test for the ADK agent with InMemorySessionService."""

import os
import sys
import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# Force mock mode for testing
os.environ["USE_LOCAL_MOCKS"] = "true"
os.environ["GOOGLE_GENAI_USE_VERTEXAI"] = "1"
os.environ["GOOGLE_CLOUD_PROJECT"] = "pidev-364807"
os.environ["GOOGLE_CLOUD_LOCATION"] = "us-central1"


@pytest.mark.asyncio
async def test_agent_creation():
    """Test that the agent can be created and has the expected tools."""
    from discount_agent.agent import root_agent

    assert root_agent.name == "discount_orchestrator"
    assert root_agent.model == "gemini-2.0-flash"
    assert len(root_agent.tools) == 5


@pytest.mark.asyncio
async def test_agent_session_creation():
    """Test that a session can be created with InMemorySessionService."""
    from google.adk.sessions import InMemorySessionService

    session_service = InMemorySessionService()
    session = await session_service.create_session(
        app_name="test_app",
        user_id="test_user",
    )
    assert session.id is not None
    assert session.app_name == "test_app"
