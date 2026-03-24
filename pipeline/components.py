"""KFP v2 lightweight pipeline components for discount selection."""

from kfp import dsl


@dsl.component(
    base_image="python:3.11-slim",
    packages_to_install=["google-cloud-bigquery>=3.20.0", "db-dtypes>=1.2.0"],
)
def fetch_input_data(
    project_id: str,
    dataset: str,
    table: str,
) -> str:
    """Fetch all product discount options from BigQuery table1."""
    from google.cloud import bigquery
    import json

    client = bigquery.Client(project=project_id)
    query = f"""
        SELECT product_id, product_name, category, discount_pct, expected_sales
        FROM `{project_id}.{dataset}.{table}`
        ORDER BY product_id, discount_pct
    """
    rows = client.query(query).result()
    products = [dict(row) for row in rows]
    return json.dumps(products)


@dsl.component(
    base_image="python:3.11-slim",
)
def select_discounts(
    products_json: str,
    overall_discount: float,
    per_product_overrides_json: str,
) -> str:
    """For each product, select the discount option closest to the target.

    Args:
        products_json: JSON array of all product rows from table1.
        overall_discount: The overall discount percentage to apply.
        per_product_overrides_json: JSON object mapping product_id to
            override discount %, e.g. '{"BEV001": 20}'. Empty string for none.
    """
    import json

    products = json.loads(products_json)
    overrides = json.loads(per_product_overrides_json) if per_product_overrides_json else {}

    # Group rows by product_id
    grouped: dict[str, list] = {}
    for row in products:
        pid = row["product_id"]
        grouped.setdefault(pid, []).append(row)

    selected = []
    for pid, options in grouped.items():
        target = overrides.get(pid, overall_discount)
        # Find the option with discount_pct closest to target
        best = min(options, key=lambda r: abs(r["discount_pct"] - target))
        selected.append(best)

    return json.dumps(selected)


@dsl.component(
    base_image="python:3.11-slim",
    packages_to_install=[
        "google-cloud-bigquery>=3.20.0",
        "google-cloud-storage>=2.14.0",
        "db-dtypes>=1.2.0",
    ],
)
def save_results(
    selected_json: str,
    project_id: str,
    dataset: str,
    output_table: str,
    bucket_name: str,
    output_blob_path: str,
) -> str:
    """Write selected discounts to BigQuery table2 and GCS json_file2."""
    import json
    from google.cloud import bigquery, storage

    selected = json.loads(selected_json)

    # --- BigQuery: overwrite table2 ---
    bq_client = bigquery.Client(project=project_id)
    table_ref = f"{project_id}.{dataset}.{output_table}"

    job_config = bigquery.LoadJobConfig(
        write_disposition=bigquery.WriteDisposition.WRITE_TRUNCATE,
        source_format=bigquery.SourceFormat.NEWLINE_DELIMITED_JSON,
        autodetect=True,
    )
    load_job = bq_client.load_table_from_json(selected, table_ref, job_config=job_config)
    load_job.result()

    # --- GCS: write json_file2 ---
    gcs_client = storage.Client(project=project_id)
    bucket = gcs_client.bucket(bucket_name)
    blob = bucket.blob(output_blob_path)
    blob.upload_from_string(json.dumps(selected, indent=2), content_type="application/json")

    return json.dumps({
        "bigquery_table": table_ref,
        "gcs_path": f"gs://{bucket_name}/{output_blob_path}",
        "rows_written": len(selected),
    })
