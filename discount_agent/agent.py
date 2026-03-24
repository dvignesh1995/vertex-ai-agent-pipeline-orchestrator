"""ADK Agent definition for the discount orchestrator."""

from google.adk.agents import Agent
from google.genai import types as genai_types
from .prompt import SYSTEM_INSTRUCTION
from .tools.gcs_tools import read_discount_constraints, read_pipeline_results
from .tools.pipeline_tools import run_discount_pipeline, check_pipeline_status
from .tools.validation_tools import validate_discount

# Limit output tokens to reduce quota usage
generate_content_config = genai_types.GenerateContentConfig(
    max_output_tokens=512,
    temperature=0.1,
)

root_agent = Agent(
    model="gemini-2.5-flash-lite",
    name="discount_orchestrator",
    description="Orchestrates FMCG product discount selection via a Vertex AI pipeline.",
    instruction=SYSTEM_INSTRUCTION,
    tools=[
        read_discount_constraints,
        read_pipeline_results,
        run_discount_pipeline,
        check_pipeline_status,
        validate_discount,
    ],
    generate_content_config=generate_content_config,
)
