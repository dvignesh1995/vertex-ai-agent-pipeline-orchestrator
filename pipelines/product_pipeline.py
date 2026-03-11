"""
Vertex AI Pipeline — Product Analysis Pipeline (KFP v2 DSL)

This pipeline queries BigQuery for products, generates summary statistics,
and writes outputs to GCS.

Pipeline inputs:
  - product_list: list of product name strings to filter
  - request_id: unique identifier for this pipeline run

Pipeline outputs:
  - filtered_results.csv  → gs://BUCKET/{request_id}/filtered_results.csv
  - summary.json          → gs://BUCKET/{request_id}/summary.json
"""

from typing import List, NamedTuple

from kfp import dsl
from kfp.dsl import Input, Output, Dataset, Artifact


# ------------------------------------------------------------------ #
# Step 1: Query BigQuery
# ------------------------------------------------------------------ #
@dsl.component(
    base_image="python:3.11-slim",
    packages_to_install=[
        "google-cloud-bigquery==3.25.*",
        "pandas==2.2.*",
        "db-dtypes==1.3.*",
    ],
)
def query_bigquery(
    project_id: str,
    product_list: List[str],
    output_dataset: Output[Dataset],
) -> None:
    """Query BigQuery products table filtered by product names."""
    import json
    import logging
    from google.cloud import bigquery

    logging.basicConfig(level=logging.INFO)
    logger = logging.getLogger("query_bigquery")

    client = bigquery.Client(project=project_id)

    # Build parameterized query
    placeholders = ", ".join([f"@product_{i}" for i in range(len(product_list))])
    query = f"""
        SELECT product_id, product_name, category, price, stock, last_updated
        FROM `{project_id}.demo_product_agent.products`
        WHERE product_name IN ({placeholders})
        ORDER BY product_id
    """

    query_params = [
        bigquery.ScalarQueryParameter(f"product_{i}", "STRING", name)
        for i, name in enumerate(product_list)
    ]

    job_config = bigquery.QueryJobConfig(query_parameters=query_params)
    logger.info("Executing BigQuery query for products: %s", product_list)

    df = client.query(query, job_config=job_config).to_dataframe()
    logger.info("Query returned %d rows", len(df))

    # Write to output artifact
    df.to_csv(output_dataset.path, index=False)
    output_dataset.metadata["row_count"] = len(df)
    output_dataset.metadata["columns"] = list(df.columns)


# ------------------------------------------------------------------ #
# Step 2: Generate Summary
# ------------------------------------------------------------------ #
@dsl.component(
    base_image="python:3.11-slim",
    packages_to_install=["pandas==2.2.*"],
)
def generate_summary(
    input_dataset: Input[Dataset],
    summary_artifact: Output[Artifact],
) -> NamedTuple("SummaryOutput", [("summary_json", str)]):
    """Compute summary statistics from filtered product data."""
    import json
    import logging
    from collections import namedtuple

    import pandas as pd

    logging.basicConfig(level=logging.INFO)
    logger = logging.getLogger("generate_summary")

    df = pd.read_csv(input_dataset.path)
    logger.info("Generating summary for %d products", len(df))

    summary = {
        "product_count": int(len(df)),
        "avg_price": round(float(df["price"].mean()), 2) if len(df) > 0 else 0.0,
        "total_stock": int(df["stock"].sum()) if len(df) > 0 else 0,
        "products": df["product_name"].tolist(),
        "categories": df["category"].unique().tolist(),
    }

    summary_str = json.dumps(summary, indent=2)
    logger.info("Summary: %s", summary_str)

    # Write summary to artifact
    with open(summary_artifact.path, "w") as f:
        f.write(summary_str)

    SummaryOutput = namedtuple("SummaryOutput", ["summary_json"])
    return SummaryOutput(summary_json=summary_str)


# ------------------------------------------------------------------ #
# Step 3: Write Outputs to GCS
# ------------------------------------------------------------------ #
@dsl.component(
    base_image="python:3.11-slim",
    packages_to_install=[
        "google-cloud-storage==2.18.*",
        "pandas==2.2.*",
    ],
)
def write_to_gcs(
    project_id: str,
    bucket_name: str,
    request_id: str,
    input_dataset: Input[Dataset],
    summary_artifact: Input[Artifact],
) -> str:
    """Write filtered_results.csv and summary.json to GCS."""
    import logging
    from google.cloud import storage

    logging.basicConfig(level=logging.INFO)
    logger = logging.getLogger("write_to_gcs")

    client = storage.Client(project=project_id)
    bucket = client.bucket(bucket_name)
    prefix = f"{request_id}/"

    # Upload filtered_results.csv
    csv_blob = bucket.blob(f"{prefix}filtered_results.csv")
    csv_blob.upload_from_filename(input_dataset.path)
    logger.info("Uploaded filtered_results.csv to gs://%s/%s", bucket_name, csv_blob.name)

    # Upload summary.json
    json_blob = bucket.blob(f"{prefix}summary.json")
    json_blob.upload_from_filename(summary_artifact.path)
    logger.info("Uploaded summary.json to gs://%s/%s", bucket_name, json_blob.name)

    gcs_output_path = f"gs://{bucket_name}/{prefix}"
    logger.info("All outputs written to %s", gcs_output_path)
    return gcs_output_path


# ------------------------------------------------------------------ #
# Pipeline Definition
# ------------------------------------------------------------------ #
@dsl.pipeline(
    name="product-analysis-pipeline",
    description="Query BigQuery for products, compute summary stats, write results to GCS.",
)
def product_analysis_pipeline(
    project_id: str,
    pipeline_bucket: str,
    product_list: List[str],
    request_id: str,
) -> None:
    """
    Product analysis pipeline.

    Args:
        project_id: GCP project ID.
        pipeline_bucket: GCS bucket for pipeline outputs (no gs:// prefix).
        product_list: List of product names to analyse.
        request_id: Unique request identifier for output path partitioning.
    """
    # Step 1 — Query BigQuery
    query_task = query_bigquery(
        project_id=project_id,
        product_list=product_list,
    )
    query_task.set_display_name("Query BigQuery Products")

    # Step 2 — Generate Summary
    summary_task = generate_summary(
        input_dataset=query_task.outputs["output_dataset"],
    )
    summary_task.set_display_name("Generate Summary Statistics")

    # Step 3 — Write to GCS
    gcs_task = write_to_gcs(
        project_id=project_id,
        bucket_name=pipeline_bucket,
        request_id=request_id,
        input_dataset=query_task.outputs["output_dataset"],
        summary_artifact=summary_task.outputs["summary_artifact"],
    )
    gcs_task.set_display_name("Write Results to GCS")
