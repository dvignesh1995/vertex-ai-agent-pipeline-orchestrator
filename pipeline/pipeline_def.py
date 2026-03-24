"""Vertex AI pipeline definition, compilation, and submission."""

import os
import tempfile
from kfp import dsl, compiler
from pipeline.components import fetch_input_data, select_discounts, save_results


@dsl.pipeline(
    name="discount-selector-pipeline",
    description="Selects optimal discount for each FMCG product based on input targets.",
)
def discount_pipeline(
    project_id: str,
    dataset: str,
    input_table: str,
    output_table: str,
    bucket_name: str,
    output_blob_path: str,
    overall_discount: float,
    per_product_overrides_json: str = "",
):
    fetch_task = fetch_input_data(
        project_id=project_id,
        dataset=dataset,
        table=input_table,
    )

    select_task = select_discounts(
        products_json=fetch_task.output,
        overall_discount=overall_discount,
        per_product_overrides_json=per_product_overrides_json,
    )

    save_results(
        selected_json=select_task.output,
        project_id=project_id,
        dataset=dataset,
        output_table=output_table,
        bucket_name=bucket_name,
        output_blob_path=output_blob_path,
    )


def compile_pipeline(output_path: str = "") -> str:
    """Compile the pipeline to YAML.

    Uses a temp file if no output_path given, to avoid filesystem issues
    in containerized environments.
    """
    if not output_path:
        fd, output_path = tempfile.mkstemp(suffix=".yaml", prefix="discount_pipeline_")
        os.close(fd)
    else:
        os.makedirs(os.path.dirname(output_path), exist_ok=True)

    compiler.Compiler().compile(
        pipeline_func=discount_pipeline,
        package_path=output_path,
    )
    return output_path


def submit_pipeline(
    overall_discount: float,
    per_product_overrides_json: str = "",
) -> dict:
    """Compile and submit the pipeline to Vertex AI.

    Returns dict with job_name and state.
    """
    from google.cloud import aiplatform

    project_id = os.environ.get("GOOGLE_CLOUD_PROJECT", "pidev-364807")
    # Pipelines must run in a real region, never "global"
    pipeline_location = os.environ.get("PIPELINE_LOCATION", "us-central1")
    bucket_name = os.environ.get("GCS_BUCKET_NAME", "adk-pipeline-orchestrator-bucket")
    dataset = os.environ.get("BQ_DATASET", "discount_pipeline")
    input_table = os.environ.get("BQ_TABLE_INPUT", "table1")
    output_table = os.environ.get("BQ_TABLE_OUTPUT", "table2")
    output_blob = os.environ.get("GCS_JSON_OUTPUT", "outputs/json_file2.json")
    pipeline_root = os.environ.get("PIPELINE_ROOT", f"gs://{bucket_name}/pipeline-runs")
    service_account = os.environ.get(
        "PIPELINE_SERVICE_ACCOUNT",
        "42485672858-compute@developer.gserviceaccount.com",
    )

    template_path = compile_pipeline()

    aiplatform.init(project=project_id, location=pipeline_location)

    job = aiplatform.PipelineJob(
        display_name="discount-selector-run",
        template_path=template_path,
        pipeline_root=pipeline_root,
        parameter_values={
            "project_id": project_id,
            "dataset": dataset,
            "input_table": input_table,
            "output_table": output_table,
            "bucket_name": bucket_name,
            "output_blob_path": output_blob,
            "overall_discount": overall_discount,
            "per_product_overrides_json": per_product_overrides_json,
        },
    )
    job.submit(service_account=service_account)

    # Clean up temp file
    try:
        os.unlink(template_path)
    except OSError:
        pass

    return {
        "job_name": job.resource_name,
        "state": str(job.state),
    }


def check_pipeline_status(job_name: str) -> dict:
    """Check the status of a submitted pipeline job."""
    from google.cloud import aiplatform

    project_id = os.environ.get("GOOGLE_CLOUD_PROJECT", "pidev-364807")
    pipeline_location = os.environ.get("PIPELINE_LOCATION", "us-central1")

    aiplatform.init(project=project_id, location=pipeline_location)
    job = aiplatform.PipelineJob.get(job_name)

    return {
        "job_name": job.resource_name,
        "state": str(job.state),
    }


if __name__ == "__main__":
    path = compile_pipeline("pipeline/compiled/discount_pipeline.yaml")
    print(f"Pipeline compiled to: {path}")
