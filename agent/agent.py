"""
Vertex AI ADK Agent — Product Analysis Assistant

Uses Google ADK with Gemini 2.0 Flash to interpret user requests,
trigger product analysis pipelines, and return summarized results.
"""

from __future__ import annotations

import logging
import os

from google.adk.agents import Agent

from .tools import check_pipeline_status, run_product_pipeline

# ------------------------------------------------------------------ #
# Logging
# ------------------------------------------------------------------ #
logging.basicConfig(
    level=logging.INFO,
    format='{"severity":"%(levelname)s","timestamp":"%(asctime)s","module":"%(name)s","message":"%(message)s"}',
)
logger = logging.getLogger("product_agent")

# ------------------------------------------------------------------ #
# Agent Configuration
# ------------------------------------------------------------------ #
AGENT_MODEL = "gemini-2.0-flash"

AGENT_INSTRUCTION = """\
You are a data analysis assistant that can run analytics pipelines on product data.

When a user asks for analysis of specific products:
1. Extract the product names from the user's message.
   Product names are lowercase, hyphenated identifiers like "alpha-toothpaste" or "beta-soap".
2. Call the `run_product_pipeline` tool with the list of product names.
3. You will receive a request_id. Let the user know the pipeline has been triggered.
4. Call the `check_pipeline_status` tool with the request_id to check if the pipeline is done.
5. If the pipeline status is COMPLETED, present the summary clearly:
   - Products analyzed (count)
   - Average price
   - Total stock
6. If the pipeline is still running, let the user know and offer to check again.
7. If the pipeline failed, inform the user and suggest retrying.

Always be concise and present numerical results in a clean, readable format.
"""

# ------------------------------------------------------------------ #
# Build Agent
# ------------------------------------------------------------------ #
root_agent = Agent(
    name="product_analysis_agent",
    model=AGENT_MODEL,
    description="Agent that runs product analytics pipelines and summarises results.",
    instruction=AGENT_INSTRUCTION,
    tools=[run_product_pipeline, check_pipeline_status],
)

logger.info("Product analysis agent initialised with model=%s", AGENT_MODEL)
