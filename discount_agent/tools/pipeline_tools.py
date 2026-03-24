"""Pipeline submission and monitoring tools for the discount agent."""

import json
import os


def _normalize_pipeline_state(raw_state: str) -> str:
    """Convert any Vertex AI pipeline state format to a simple, clear string.

    Vertex AI returns states in various formats depending on SDK version:
      - "PipelineState.PIPELINE_STATE_SUCCEEDED"
      - "4" (enum int)
      - "PIPELINE_STATE_SUCCEEDED"
    This normalizes all of them to: SUCCEEDED, FAILED, RUNNING, PENDING, CANCELLED, etc.
    """
    s = str(raw_state).upper()

    # Map enum integers (google.cloud.aiplatform_v1.types.PipelineState)
    int_map = {
        "0": "UNSPECIFIED",
        "1": "QUEUED",
        "2": "PENDING",
        "3": "RUNNING",
        "4": "SUCCEEDED",
        "5": "FAILED",
        "6": "CANCELLING",
        "7": "CANCELLED",
        "8": "PAUSED",
    }
    if s in int_map:
        return int_map[s]

    # Strip prefixes: "PipelineState.PIPELINE_STATE_SUCCEEDED" -> "SUCCEEDED"
    for prefix in ("PIPELINESTATE.", "PIPELINE_STATE_", "PIPELINE_STATE."):
        s = s.replace(prefix, "")

    return s.strip()


def run_discount_pipeline(overall_discount: float, per_product_overrides: str = "") -> dict:
    """Submit the discount selector pipeline.

    Args:
        overall_discount: The overall discount percentage to apply to all products.
        per_product_overrides: JSON string mapping product_id to override discount %,
            e.g. '{"BEV001": 20, "SNK003": 10}'. Pass empty string for no overrides.

    Returns:
        Dict with 'status', 'job_name', and 'message'.
    """
    use_mocks = os.environ.get("USE_LOCAL_MOCKS", "false").lower() == "true"

    if use_mocks:
        return _run_local_mock(overall_discount, per_product_overrides)

    try:
        from pipeline.pipeline_def import submit_pipeline

        result = submit_pipeline(
            overall_discount=overall_discount,
            per_product_overrides_json=per_product_overrides or "",
        )
        return {
            "status": "submitted",
            "job_name": result["job_name"],
            "message": "Pipeline submitted. Call check_pipeline_status with this job_name to monitor.",
        }
    except Exception as e:
        return {
            "status": "error",
            "job_name": "",
            "message": f"Pipeline submission failed: {e}",
        }


def check_pipeline_status(job_name: str) -> dict:
    """Check the current status of a pipeline job.

    Args:
        job_name: The resource name of the pipeline job.

    Returns:
        Dict with 'job_name', 'state' (one of: SUCCEEDED, FAILED, RUNNING, PENDING,
        CANCELLED, QUEUED), and 'finished' (bool).
    """
    use_mocks = os.environ.get("USE_LOCAL_MOCKS", "false").lower() == "true"

    if use_mocks:
        return {
            "job_name": job_name,
            "state": "SUCCEEDED",
            "finished": True,
            "message": "Pipeline completed successfully (local mock).",
        }

    try:
        from pipeline.pipeline_def import check_pipeline_status as _check

        result = _check(job_name)
        raw_state = result["state"]
        state = _normalize_pipeline_state(raw_state)

        terminal_states = {"SUCCEEDED", "FAILED", "CANCELLED"}
        finished = state in terminal_states

        if state == "SUCCEEDED":
            msg = "Pipeline completed successfully. Call read_pipeline_results now."
        elif state == "FAILED":
            msg = "Pipeline failed. Inform the user and ask if they want to retry."
        elif state == "CANCELLED":
            msg = "Pipeline was cancelled."
        else:
            msg = f"Pipeline is {state.lower()}. Ask user to wait, then call check_pipeline_status again."

        return {
            "job_name": result["job_name"],
            "state": state,
            "finished": finished,
            "message": msg,
        }
    except Exception as e:
        return {
            "job_name": job_name,
            "state": "ERROR",
            "finished": False,
            "message": f"Failed to check status: {e}. Try calling check_pipeline_status again.",
        }


def _run_local_mock(overall_discount: float, per_product_overrides: str) -> dict:
    """Run the discount selection logic locally without Vertex AI."""
    data_dir = os.path.join(os.path.dirname(__file__), "..", "..", "data")

    # Read input data
    with open(os.path.join(data_dir, "table1_seed.json"), "r") as f:
        products = json.load(f)

    overrides = json.loads(per_product_overrides) if per_product_overrides else {}

    # Group by product_id
    grouped: dict[str, list] = {}
    for row in products:
        pid = row["product_id"]
        grouped.setdefault(pid, []).append(row)

    # Select closest discount for each product
    selected = []
    for pid, options in grouped.items():
        target = overrides.get(pid, overall_discount)
        best = min(options, key=lambda r: abs(r["discount_pct"] - target))
        selected.append(best)

    # Write mock output
    output_path = os.path.join(data_dir, "mock_output.json")
    with open(output_path, "w") as f:
        json.dump(selected, f, indent=2)

    return {
        "status": "completed",
        "job_name": "local-mock-job",
        "message": f"Pipeline completed locally. Selected discounts for {len(selected)} products.",
    }
