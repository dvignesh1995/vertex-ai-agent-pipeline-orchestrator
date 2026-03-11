"""
Agent Tools — run_product_pipeline & check_pipeline_status

These tools are registered with the ADK agent and call the
Pipeline Executor Cloud Run service over HTTP.
"""

from __future__ import annotations

import json
import logging
import os
import uuid
from typing import Any

import httpx
from tenacity import retry, stop_after_attempt, wait_exponential

# ------------------------------------------------------------------ #
# Configuration
# ------------------------------------------------------------------ #
PIPELINE_EXECUTOR_URL = os.environ.get(
    "PIPELINE_EXECUTOR_URL",
    "http://localhost:8080",
)
HTTP_TIMEOUT = 30  # seconds

logger = logging.getLogger("agent_tools")

# ------------------------------------------------------------------ #
# HTTP Client
# ------------------------------------------------------------------ #
_http_client: httpx.Client | None = None


def _get_client() -> httpx.Client:
    """Return a cached httpx client."""
    global _http_client
    if _http_client is None:
        _http_client = httpx.Client(timeout=HTTP_TIMEOUT)
    return _http_client


# ------------------------------------------------------------------ #
# Tool 1: run_product_pipeline
# ------------------------------------------------------------------ #
@retry(
    stop=stop_after_attempt(3),
    wait=wait_exponential(multiplier=1, min=2, max=10),
    reraise=True,
)
def _call_run_pipeline(products: list[str], request_id: str) -> dict[str, Any]:
    """HTTP call to POST /run_pipeline with retry."""
    client = _get_client()
    response = client.post(
        f"{PIPELINE_EXECUTOR_URL}/run_pipeline",
        json={"products": products, "request_id": request_id},
    )
    response.raise_for_status()
    return response.json()


def run_product_pipeline(products: list[str]) -> dict[str, Any]:
    """
    Trigger the product analysis pipeline for the given products.

    Args:
        products: List of product name strings to analyse,
                  e.g. ["alpha-toothpaste", "beta-soap"].

    Returns:
        A dictionary with request_id, job_id, status, and message.
    """
    request_id = str(uuid.uuid4())
    logger.info(
        "run_product_pipeline called: products=%s, request_id=%s",
        products,
        request_id,
    )

    try:
        result = _call_run_pipeline(products=products, request_id=request_id)
        logger.info("Pipeline triggered successfully: %s", result)
        return result
    except httpx.HTTPStatusError as exc:
        error_detail = exc.response.text if exc.response else str(exc)
        logger.error("Pipeline trigger failed (HTTP %s): %s", exc.response.status_code, error_detail)
        return {
            "request_id": request_id,
            "status": "ERROR",
            "message": f"Failed to trigger pipeline: {error_detail}",
        }
    except Exception as exc:
        logger.exception("Pipeline trigger failed: %s", exc)
        return {
            "request_id": request_id,
            "status": "ERROR",
            "message": f"Failed to trigger pipeline: {exc}",
        }


# ------------------------------------------------------------------ #
# Tool 2: check_pipeline_status
# ------------------------------------------------------------------ #
@retry(
    stop=stop_after_attempt(3),
    wait=wait_exponential(multiplier=1, min=1, max=5),
    reraise=True,
)
def _call_pipeline_status(request_id: str) -> dict[str, Any]:
    """HTTP call to GET /pipeline_status/{request_id} with retry."""
    client = _get_client()
    response = client.get(
        f"{PIPELINE_EXECUTOR_URL}/pipeline_status/{request_id}",
    )
    response.raise_for_status()
    return response.json()


def check_pipeline_status(request_id: str) -> dict[str, Any]:
    """
    Check the status of a previously triggered pipeline.

    Args:
        request_id: The unique request identifier returned by run_product_pipeline.

    Returns:
        A dictionary with request_id, status, and optionally summary data.
    """
    logger.info("check_pipeline_status called: request_id=%s", request_id)

    try:
        result = _call_pipeline_status(request_id=request_id)
        logger.info("Pipeline status: %s", result.get("status"))
        return result
    except httpx.HTTPStatusError as exc:
        error_detail = exc.response.text if exc.response else str(exc)
        logger.error("Status check failed (HTTP %s): %s", exc.response.status_code, error_detail)
        return {
            "request_id": request_id,
            "status": "ERROR",
            "message": f"Failed to check status: {error_detail}",
        }
    except Exception as exc:
        logger.exception("Status check failed: %s", exc)
        return {
            "request_id": request_id,
            "status": "ERROR",
            "message": f"Failed to check status: {exc}",
        }
