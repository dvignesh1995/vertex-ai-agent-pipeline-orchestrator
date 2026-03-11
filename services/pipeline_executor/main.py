"""
Pipeline Executor — Cloud Run Service

Provides two endpoints:
  POST /run_pipeline       — Trigger a Vertex AI pipeline job
  GET  /pipeline_status/{request_id} — Check pipeline status & retrieve results

Environment variables:
  PROJECT_ID, REGION, PIPELINE_BUCKET, PIPELINE_TEMPLATE_URI
"""

from __future__ import annotations

import json
import logging
import os
import uuid
from datetime import datetime, timezone
from typing import Any

import uvicorn
from fastapi import FastAPI, HTTPException
from google.cloud import aiplatform, storage
from google.cloud.firestore import Client as FirestoreClient
from pydantic import BaseModel, Field
from tenacity import retry, stop_after_attempt, wait_exponential

# ------------------------------------------------------------------ #
# Configuration
# ------------------------------------------------------------------ #
PROJECT_ID = os.environ.get("PROJECT_ID", "")
REGION = os.environ.get("REGION", "us-central1")
PIPELINE_BUCKET = os.environ.get("PIPELINE_BUCKET", "")
PIPELINE_TEMPLATE_URI = os.environ.get("PIPELINE_TEMPLATE_URI", "")

# ------------------------------------------------------------------ #
# Logging
# ------------------------------------------------------------------ #
logging.basicConfig(
    level=logging.INFO,
    format='{"severity":"%(levelname)s","timestamp":"%(asctime)s","module":"%(name)s","message":"%(message)s"}',
)
logger = logging.getLogger("pipeline_executor")

# ------------------------------------------------------------------ #
# FastAPI App
# ------------------------------------------------------------------ #
app = FastAPI(
    title="Pipeline Executor Service",
    description="Trigger and monitor Vertex AI product analysis pipelines.",
    version="1.0.0",
)

# Firestore client (lazy init)
_firestore_client: FirestoreClient | None = None


def get_firestore() -> FirestoreClient:
    """Return a cached Firestore client."""
    global _firestore_client
    if _firestore_client is None:
        _firestore_client = FirestoreClient(project=PROJECT_ID)
    return _firestore_client


# ------------------------------------------------------------------ #
# Request / Response Models
# ------------------------------------------------------------------ #
class RunPipelineRequest(BaseModel):
    """POST /run_pipeline request body."""

    products: list[str] = Field(
        ...,
        min_length=1,
        description="Product names to analyse",
        examples=[["alpha-toothpaste", "beta-soap"]],
    )
    request_id: str = Field(
        default_factory=lambda: str(uuid.uuid4()),
        description="Unique request identifier (auto-generated if omitted)",
    )


class RunPipelineResponse(BaseModel):
    """POST /run_pipeline response body."""

    request_id: str
    job_id: str
    status: str
    message: str


class PipelineStatusResponse(BaseModel):
    """GET /pipeline_status response body."""

    request_id: str
    status: str
    summary: dict[str, Any] | None = None
    message: str = ""


# ------------------------------------------------------------------ #
# Health check
# ------------------------------------------------------------------ #
@app.get("/health")
async def health() -> dict[str, str]:
    """Health check endpoint."""
    return {"status": "healthy", "service": "pipeline-executor"}


# ------------------------------------------------------------------ #
# POST /run_pipeline
# ------------------------------------------------------------------ #
@app.post("/run_pipeline", response_model=RunPipelineResponse)
async def run_pipeline(request: RunPipelineRequest) -> RunPipelineResponse:
    """Validate parameters, submit a Vertex AI pipeline job, return job ID."""
    logger.info(
        "Received pipeline request: request_id=%s, products=%s",
        request.request_id,
        request.products,
    )

    # Validate configuration
    if not all([PROJECT_ID, REGION, PIPELINE_BUCKET, PIPELINE_TEMPLATE_URI]):
        raise HTTPException(
            status_code=500,
            detail="Server misconfiguration — missing environment variables.",
        )

    try:
        job_id = _submit_pipeline_job(
            request_id=request.request_id,
            products=request.products,
        )
    except Exception as exc:
        logger.exception("Pipeline submission failed: %s", exc)
        raise HTTPException(status_code=502, detail=f"Pipeline submission failed: {exc}") from exc

    # Persist to Firestore
    _save_session(
        request_id=request.request_id,
        job_id=job_id,
        products=request.products,
        status="PENDING",
    )

    logger.info("Pipeline job submitted: job_id=%s", job_id)
    return RunPipelineResponse(
        request_id=request.request_id,
        job_id=job_id,
        status="PENDING",
        message="Pipeline job submitted successfully.",
    )


# ------------------------------------------------------------------ #
# GET /pipeline_status/{request_id}
# ------------------------------------------------------------------ #
@app.get("/pipeline_status/{request_id}", response_model=PipelineStatusResponse)
async def pipeline_status(request_id: str) -> PipelineStatusResponse:
    """Check Vertex AI pipeline status and fetch results if completed."""
    logger.info("Checking pipeline status for request_id=%s", request_id)

    # Look up the job in Firestore
    db = get_firestore()
    doc_ref = db.collection("agent_sessions").document(request_id)
    doc = doc_ref.get()

    if not doc.exists:
        raise HTTPException(status_code=404, detail=f"Request {request_id} not found.")

    session = doc.to_dict() or {}
    job_id = session.get("pipeline_job_id", "")

    # Query Vertex AI for latest status
    try:
        aiplatform.init(project=PROJECT_ID, location=REGION)
        job = aiplatform.PipelineJob.get(resource_name=job_id)
        current_status = _map_pipeline_state(job.state)
    except Exception as exc:
        logger.warning("Could not fetch pipeline state: %s", exc)
        current_status = session.get("pipeline_status", "UNKNOWN")

    # Update Firestore with latest status
    doc_ref.update({"pipeline_status": current_status})

    # If completed, fetch summary.json from GCS
    summary: dict[str, Any] | None = None
    if current_status == "COMPLETED":
        summary = _read_summary_from_gcs(request_id)

    return PipelineStatusResponse(
        request_id=request_id,
        status=current_status,
        summary=summary,
        message=f"Pipeline is {current_status.lower()}.",
    )


# ------------------------------------------------------------------ #
# Internal Helpers
# ------------------------------------------------------------------ #
@retry(
    stop=stop_after_attempt(3),
    wait=wait_exponential(multiplier=1, min=2, max=10),
    reraise=True,
)
def _submit_pipeline_job(request_id: str, products: list[str]) -> str:
    """Submit a Vertex AI PipelineJob with retry logic."""
    aiplatform.init(project=PROJECT_ID, location=REGION)

    pipeline_params = {
        "project_id": PROJECT_ID,
        "pipeline_bucket": PIPELINE_BUCKET,
        "product_list": products,
        "request_id": request_id,
    }

    job = aiplatform.PipelineJob(
        display_name=f"product-analysis-{request_id[:8]}",
        template_path=PIPELINE_TEMPLATE_URI,
        parameter_values=pipeline_params,
        pipeline_root=f"gs://{PIPELINE_BUCKET}/pipeline-runs",
    )

    job.submit(
        service_account=f"pipeline-service-account@{PROJECT_ID}.iam.gserviceaccount.com"
    )
    logger.info("Submitted pipeline job: %s", job.resource_name)
    return job.resource_name


def _map_pipeline_state(state) -> str:
    """Map Vertex AI PipelineState enum to a human-readable string."""
    # state is a gapic PipelineState enum — convert to its name string
    state_name = state.name if hasattr(state, "name") else str(state)
    state_map = {
        "PIPELINE_STATE_UNSPECIFIED": "PENDING",
        "PIPELINE_STATE_QUEUED": "PENDING",
        "PIPELINE_STATE_PENDING": "PENDING",
        "PIPELINE_STATE_RUNNING": "RUNNING",
        "PIPELINE_STATE_SUCCEEDED": "COMPLETED",
        "PIPELINE_STATE_FAILED": "FAILED",
        "PIPELINE_STATE_CANCELLING": "RUNNING",
        "PIPELINE_STATE_CANCELLED": "CANCELLED",
        "PIPELINE_STATE_PAUSED": "PAUSED",
    }
    return state_map.get(state_name, "UNKNOWN")


def _read_summary_from_gcs(request_id: str) -> dict[str, Any] | None:
    """Read summary.json from GCS for a completed pipeline."""
    try:
        client = storage.Client(project=PROJECT_ID)
        bucket = client.bucket(PIPELINE_BUCKET)
        blob = bucket.blob(f"{request_id}/summary.json")

        if not blob.exists():
            logger.warning("summary.json not found for request_id=%s", request_id)
            return None

        content = blob.download_as_text()
        return json.loads(content)
    except Exception as exc:
        logger.exception("Failed to read summary from GCS: %s", exc)
        return None


def _save_session(
    request_id: str,
    job_id: str,
    products: list[str],
    status: str,
) -> None:
    """Persist session data to Firestore."""
    db = get_firestore()
    doc_ref = db.collection("agent_sessions").document(request_id)
    doc_ref.set(
        {
            "session_id": request_id,
            "user_request": f"Analyse products: {', '.join(products)}",
            "request_id": request_id,
            "pipeline_job_id": job_id,
            "pipeline_status": status,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
    )
    logger.info("Session saved to Firestore: request_id=%s", request_id)


# ------------------------------------------------------------------ #
# Entry point
# ------------------------------------------------------------------ #
if __name__ == "__main__":
    port = int(os.environ.get("PORT", 8080))
    uvicorn.run(app, host="0.0.0.0", port=port, log_level="info")
