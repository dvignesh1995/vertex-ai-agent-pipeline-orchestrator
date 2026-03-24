"""GCS read/write tools for the discount agent."""

import json
import os


def read_discount_constraints() -> dict:
    """Read the min and max discount percentages from jsonfile1 in GCS.

    Returns:
        Dict with 'min_discount_pct' and 'max_discount_pct'.
    """
    use_mocks = os.environ.get("USE_LOCAL_MOCKS", "false").lower() == "true"

    if use_mocks:
        # Read from local seed data
        data_dir = os.path.join(os.path.dirname(__file__), "..", "..", "data")
        file_path = os.path.join(data_dir, "jsonfile1.json")
        with open(file_path, "r") as f:
            return json.load(f)

    from google.cloud import storage

    bucket_name = os.environ.get("GCS_BUCKET_NAME", "adk-pipeline-orchestrator-bucket")
    blob_path = os.environ.get("GCS_JSON_INPUT", "inputs/jsonfile1.json")

    client = storage.Client()
    bucket = client.bucket(bucket_name)
    blob = bucket.blob(blob_path)
    content = blob.download_as_text()
    return json.loads(content)


def read_pipeline_results() -> dict:
    """Read the pipeline output (json_file2) from GCS.

    Returns:
        Dict with 'products' (list of selected discount rows) and 'source'.
    """
    use_mocks = os.environ.get("USE_LOCAL_MOCKS", "false").lower() == "true"

    if use_mocks:
        # Read from local mock output
        data_dir = os.path.join(os.path.dirname(__file__), "..", "..", "data")
        file_path = os.path.join(data_dir, "mock_output.json")
        if not os.path.exists(file_path):
            return {"error": "No pipeline output found. The pipeline may not have run yet."}
        with open(file_path, "r") as f:
            products = json.load(f)
        return {"products": products, "source": "local_mock"}

    from google.cloud import storage

    bucket_name = os.environ.get("GCS_BUCKET_NAME", "adk-pipeline-orchestrator-bucket")
    blob_path = os.environ.get("GCS_JSON_OUTPUT", "outputs/json_file2.json")

    client = storage.Client()
    bucket = client.bucket(bucket_name)
    blob = bucket.blob(blob_path)

    if not blob.exists():
        return {"error": "No pipeline output found. The pipeline may not have run yet."}

    content = blob.download_as_text()
    products = json.loads(content)
    return {"products": products, "source": f"gs://{bucket_name}/{blob_path}"}
