# ADK Agent Pipeline Orchestrator - Detailed Documentation

## Table of Contents

1. [Overview](#overview)
2. [Data Model](#data-model)
3. [Folder Structure & File Reference](#folder-structure--file-reference)
4. [ADK Agent Details](#adk-agent-details)
5. [Vertex AI Pipeline Details](#vertex-ai-pipeline-details)
6. [Backend API Reference](#backend-api-reference)
7. [Frontend Details](#frontend-details)
8. [GCP Infrastructure](#gcp-infrastructure)
9. [Local Development](#local-development)
10. [Deployment Guide](#deployment-guide)
11. [Troubleshooting](#troubleshooting)

---

## Overview

This project is a Proof of Concept (POC) demonstrating how a Google ADK (Agent Development Kit) agent can orchestrate a Vertex AI data pipeline. The use case is FMCG product discount selection:

- 10 products across 2 categories, each with 5 discount options
- An AI agent guides the user through selecting discounts
- A Vertex AI pipeline processes the selections and saves results
- Results are displayed back to the user through a chatbot interface

**Key design principle**: Minimal, POC-style implementation focused on demonstrating capabilities rather than production hardening.

---

## Data Model

### BigQuery table1 (Input)

| Column | Type | Description |
|--------|------|-------------|
| product_id | STRING | Unique identifier (e.g., BEV001, SNK001) |
| product_name | STRING | Human-readable name |
| category | STRING | Parent category: "Beverages" or "Snacks" |
| discount_pct | INTEGER | Discount percentage option (5, 10, 15, 20, 25) |
| expected_sales | INTEGER | Expected sales units at this discount level |

Each product has exactly 5 rows (one per discount option), totaling 50 rows.

### BigQuery table2 (Output)

Same schema as table1 but contains only 1 row per product (the selected discount). Written by the pipeline with WRITE_TRUNCATE disposition (overwritten each run).

### GCS jsonfile1 (Input Config)

```json
{
  "min_discount_pct": 5,
  "max_discount_pct": 25
}
```

Located at `gs://<bucket>/inputs/jsonfile1.json`. Read by the agent at conversation start to inform the user of valid discount ranges.

### GCS json_file2 (Pipeline Output)

```json
[
  {
    "product_id": "BEV001",
    "product_name": "Cola 500ml",
    "category": "Beverages",
    "discount_pct": 15,
    "expected_sales": 2500
  },
  ...
]
```

Located at `gs://<bucket>/outputs/json_file2.json`. Written by the pipeline, read by the agent to display results.

### Products Reference

**Beverages:**
| ID | Name |
|----|------|
| BEV001 | Cola 500ml |
| BEV002 | Orange Juice 1L |
| BEV003 | Sparkling Water 750ml |
| BEV004 | Energy Drink 250ml |
| BEV005 | Green Tea 500ml |

**Snacks:**
| ID | Name |
|----|------|
| SNK001 | Potato Chips 150g |
| SNK002 | Chocolate Bar 100g |
| SNK003 | Salted Pretzels 200g |
| SNK004 | Trail Mix 250g |
| SNK005 | Granola Bars 6pk |

---

## Folder Structure & File Reference

### Root Files

| File | Purpose |
|------|---------|
| `.gitignore` | Excludes venv, .env, __pycache__, compiled pipelines, Streamlit secrets |
| `.env.example` | Template for all environment variables with descriptions |
| `requirements.txt` | Python dependencies for the full project |
| `requirements-dev.txt` | Adds pytest for development |

### `data/` - Seed Data

| File | Purpose |
|------|---------|
| `table1_seed.json` | 50 rows of FMCG product data (10 products x 5 discount options). NDJSON format for BigQuery loading. |
| `jsonfile1.json` | Discount constraints config (min: 5%, max: 25%) |

### `discount_agent/` - ADK Agent Package

This follows the ADK convention: `__init__.py` must contain `from . import agent`, and `agent.py` must define `root_agent`.

| File | Purpose |
|------|---------|
| `__init__.py` | Package init with `from . import agent` (ADK requirement) |
| `agent.py` | Defines `root_agent` - the main Agent instance with model, tools, and instruction |
| `prompt.py` | Contains `SYSTEM_INSTRUCTION` - the detailed agent behavior specification |
| `tools/__init__.py` | Tools subpackage init |
| `tools/validation_tools.py` | `validate_discount()` - checks discount is within min/max range |
| `tools/gcs_tools.py` | `read_discount_constraints()` - reads jsonfile1; `read_pipeline_results()` - reads json_file2 |
| `tools/pipeline_tools.py` | `run_discount_pipeline()` - submits pipeline; `check_pipeline_status()` - monitors pipeline |

**Agent Tools Summary:**

1. **`read_discount_constraints()`** - Reads min/max discount from GCS (or local file in mock mode). Called at conversation start.
2. **`validate_discount(discount_pct, min_pct, max_pct)`** - Pure validation. Returns `{valid: bool, message: str}`.
3. **`run_discount_pipeline(overall_discount, per_product_overrides)`** - Submits the Vertex AI pipeline (or runs in-process in mock mode). Returns job name.
4. **`check_pipeline_status(job_name)`** - Returns current pipeline state. In mock mode, always returns SUCCEEDED.
5. **`read_pipeline_results()`** - Reads the pipeline output JSON from GCS (or local mock file).

### `pipeline/` - Vertex AI KFP Pipeline

| File | Purpose |
|------|---------|
| `__init__.py` | Package init |
| `components.py` | Three KFP v2 lightweight Python components |
| `pipeline_def.py` | Pipeline definition, compilation, and submission helpers |
| `compiled/` | Directory for compiled pipeline YAML (gitignored) |

**Pipeline Components:**

1. **`fetch_input_data`** - Queries BigQuery table1 for all product data. Returns JSON string.
2. **`select_discounts`** - Core business logic: for each product, selects the discount option with `discount_pct` closest to the target (overall or per-product override).
3. **`save_results`** - Writes selected data to BigQuery table2 (WRITE_TRUNCATE) and GCS json_file2.

**Pipeline flow:** `fetch_input_data` -> `select_discounts` -> `save_results`

### `backend/` - FastAPI Backend

| File | Purpose |
|------|---------|
| `__init__.py` | Package init |
| `main.py` | FastAPI app with health, session, and chat endpoints |
| `requirements.txt` | Backend-specific Python dependencies |
| `Dockerfile` | Container image for Cloud Run deployment |

**API Endpoints:**

| Method | Path | Description |
|--------|------|-------------|
| GET | `/health` | Health check |
| POST | `/sessions?user_id=` | Create a new agent session |
| POST | `/chat?session_id=&user_id=&message=` | Send message, get full response |
| POST | `/chat/stream?session_id=&user_id=&message=` | Send message, get SSE stream |

**Session Management:**
- **Local**: `InMemorySessionService` (no persistence across restarts)
- **Cloud**: `DatabaseSessionService` with Cloud SQL PostgreSQL (configured via `SESSION_DB_URL`)

### `frontend/` - Streamlit Dashboard

| File | Purpose |
|------|---------|
| `__init__.py` | Package init |
| `app.py` | Main Streamlit application with chat UI |
| `auth.py` | Password gate (reads from `APP_PASSWORD` env var) |
| `chat_client.py` | `AgentClient` class wrapping backend HTTP calls |
| `.streamlit/config.toml` | Streamlit server configuration (port 8080 for Cloud Run) |
| `requirements.txt` | Frontend-specific dependencies |
| `Dockerfile` | Container image for Cloud Run deployment |

### `scripts/` - PowerShell Scripts

| Script | Purpose |
|--------|---------|
| `setup_venv.ps1` | Creates Python venv, installs all dependencies |
| `run_local.ps1` | Starts backend (port 8000) + frontend (port 8501) locally |
| `setup_gcp_infra.ps1` | Creates all GCP resources (APIs, bucket, BQ, Cloud SQL, service account) |
| `seed_bigquery.ps1` | Loads table1_seed.json into BigQuery |
| `seed_gcs.ps1` | Uploads jsonfile1.json to GCS bucket |
| `deploy_cloud_run.ps1` | Builds and deploys both Cloud Run services |

### `tests/` - Test Suite

| File | Purpose |
|------|---------|
| `test_tools.py` | Unit tests for validation, GCS, and pipeline tools in mock mode |
| `test_pipeline_components.py` | Unit tests for the discount selection logic |
| `test_agent_local.py` | Integration tests for agent creation and session management |

---

## ADK Agent Details

### Agent Configuration

```python
Agent(
    model="gemini-2.0-flash",
    name="discount_orchestrator",
    description="Orchestrates FMCG product discount selection via a Vertex AI pipeline.",
    instruction=SYSTEM_INSTRUCTION,
    tools=[...],
)
```

### System Instruction Workflow

The agent follows a strict 6-step workflow encoded in `prompt.py`:

1. **Greet & Load** - Call `read_discount_constraints`, report range
2. **Collect Overall Discount** - Mandatory input, validated
3. **Collect Overrides** - Optional per-product discounts
4. **Confirm & Run** - Summarize inputs, get user permission, submit pipeline
5. **Monitor & Report** - Poll status, read results, display table
6. **Loop** - Ask to repeat

### Mock Mode

When `USE_LOCAL_MOCKS=true`:
- GCS tools read from `data/` directory instead of GCS
- Pipeline tools run the selection logic in-process (no Vertex AI)
- Pipeline status always returns SUCCEEDED
- Results are written to `data/mock_output.json`

This enables full end-to-end local testing without any GCP resources.

---

## Vertex AI Pipeline Details

### Pipeline Parameters

| Parameter | Type | Description |
|-----------|------|-------------|
| project_id | str | GCP project ID |
| dataset | str | BigQuery dataset name |
| input_table | str | Source table (table1) |
| output_table | str | Destination table (table2) |
| bucket_name | str | GCS bucket name |
| output_blob_path | str | GCS path for json_file2 |
| overall_discount | float | Overall discount percentage |
| per_product_overrides_json | str | JSON string of product-specific overrides |

### Discount Selection Logic

For each product:
1. Get the target discount: use per-product override if provided, otherwise use overall_discount
2. From the product's 5 discount options (5%, 10%, 15%, 20%, 25%), select the one with `discount_pct` closest to the target
3. If equidistant, the lower option is selected (due to `min()` behavior)

### Compilation & Submission

```python
# Compile to YAML
from pipeline.pipeline_def import compile_pipeline
compile_pipeline("pipeline/compiled/discount_pipeline.yaml")

# Submit to Vertex AI
from pipeline.pipeline_def import submit_pipeline
result = submit_pipeline(overall_discount=15.0, per_product_overrides_json='{"BEV001": 20}')
```

---

## Backend API Reference

### POST /sessions

Creates a new agent conversation session.

**Query Parameters:**
- `user_id` (str, default: "default_user")

**Response:**
```json
{"session_id": "uuid-string", "user_id": "default_user"}
```

### POST /chat

Sends a message and returns the complete agent response.

**Query Parameters:**
- `session_id` (str) - From /sessions response
- `user_id` (str)
- `message` (str) - User's message text

**Response:**
```json
{"response": "Agent's full response text", "session_id": "uuid-string"}
```

### POST /chat/stream

Same as /chat but returns Server-Sent Events for streaming.

**Response:** SSE stream with `data: {"text": "chunk"}` events, ending with `data: [DONE]`.

---

## Frontend Details

### Authentication

Simple password gate using `APP_PASSWORD` environment variable. Default for local development: `demo123`.

### Chat Flow

1. On page load, `check_password()` prompts for password
2. After auth, creates a backend session via `AgentClient.create_session()`
3. Sends initial "Hello" to trigger agent's greeting workflow
4. User messages are sent via `AgentClient.send_message()` (synchronous mode)
5. Chat history is maintained in `st.session_state.messages`

### Streamlit Components Used

- `st.chat_message()` - Message bubbles for user/assistant
- `st.chat_input()` - Input field at bottom
- `st.spinner()` - Loading indicator during API calls
- `st.session_state` - Persist session across reruns

---

## GCP Infrastructure

### Required APIs

- `aiplatform.googleapis.com` - Vertex AI
- `run.googleapis.com` - Cloud Run
- `sqladmin.googleapis.com` - Cloud SQL Admin
- `bigquery.googleapis.com` - BigQuery
- `storage.googleapis.com` - Cloud Storage
- `cloudbuild.googleapis.com` - Cloud Build (for deploying)
- `artifactregistry.googleapis.com` - Artifact Registry (for container images)

### Service Account: `adk-backend-sa`

| Role | Purpose |
|------|---------|
| `roles/aiplatform.user` | Submit and monitor Vertex AI pipelines |
| `roles/bigquery.dataEditor` | Read/write BigQuery tables |
| `roles/bigquery.jobUser` | Run BigQuery query jobs |
| `roles/storage.objectAdmin` | Read/write GCS objects |
| `roles/cloudsql.client` | Connect to Cloud SQL instances |
| `roles/run.invoker` | Allow service-to-service calls |

### Cloud SQL Instance

- **Name**: adk-agent-db
- **Version**: PostgreSQL 15
- **Tier**: db-f1-micro (minimal for POC)
- **Database**: agent_db
- **Connection**: Via Cloud SQL Proxy Unix socket on Cloud Run

### GCS Bucket Layout

```
gs://adk-pipeline-orchestrator-bucket/
├── inputs/
│   └── jsonfile1.json        # Discount constraints
├── outputs/
│   └── json_file2.json       # Pipeline results
└── pipeline-runs/            # Vertex AI pipeline artifacts
```

---

## Local Development

### Environment Setup

```powershell
# Create and activate virtual environment
.\scripts\setup_venv.ps1
.\venv\Scripts\Activate.ps1

# Copy environment template
cp .env.example .env
# Set USE_LOCAL_MOCKS=true in .env
```

### Running Tests

```powershell
# All tests
python -m pytest tests/ -v

# Specific test file
python -m pytest tests/test_pipeline_components.py -v

# With output
python -m pytest tests/ -v -s
```

### Running Locally

```powershell
# Option 1: Use the run script (starts both services)
.\scripts\run_local.ps1

# Option 2: Start manually in separate terminals
# Terminal 1 - Backend:
$env:USE_LOCAL_MOCKS="true"
python -m uvicorn backend.main:app --port 8000 --reload

# Terminal 2 - Frontend:
$env:BACKEND_URL="http://localhost:8000"
$env:APP_PASSWORD="demo123"
streamlit run frontend/app.py --server.port 8501
```

### Testing the ADK Agent Directly

```powershell
# Use ADK's built-in web UI (requires GOOGLE_GENAI_USE_VERTEXAI=1 and auth)
adk web discount_agent
```

---

## Deployment Guide

### Step-by-Step

1. **Setup GCP infrastructure:**
   ```powershell
   .\scripts\setup_gcp_infra.ps1
   ```
   This creates: APIs, GCS bucket, BQ dataset, Cloud SQL instance, service account.

2. **Seed data:**
   ```powershell
   .\scripts\seed_bigquery.ps1
   .\scripts\seed_gcs.ps1
   ```

3. **Configure .env:**
   Update `.env` with real passwords and set `USE_LOCAL_MOCKS=false`.

4. **Deploy:**
   ```powershell
   .\scripts\deploy_cloud_run.ps1
   ```
   This builds and deploys both Cloud Run services.

5. **Verify:**
   Open the frontend URL printed by the deploy script.

---

## Troubleshooting

### Common Issues

**"Cannot connect to backend"** in Streamlit:
- Ensure backend is running on the expected port
- Check `BACKEND_URL` environment variable
- Verify backend health: `curl http://localhost:8000/health`

**Pipeline fails with permission error:**
- Ensure the service account has all required roles
- Run `.\scripts\setup_gcp_infra.ps1` again to re-apply IAM bindings

**Cloud SQL connection timeout:**
- On Cloud Run, ensure `--add-cloudsql-instances` flag is set
- Check the `SESSION_DB_URL` format includes the socket path
- Verify Cloud SQL instance is running: `gcloud sql instances list`

**Agent doesn't respond:**
- Check that `GOOGLE_GENAI_USE_VERTEXAI=1` is set
- Verify `gcloud auth` is active with Vertex AI permissions
- Check backend logs: `gcloud run logs read adk-backend --region us-central1`

**Tests fail with import errors:**
- Ensure you're running from the project root
- Activate the virtual environment: `.\venv\Scripts\Activate.ps1`

### Environment Variables Reference

| Variable | Default | Description |
|----------|---------|-------------|
| `GOOGLE_CLOUD_PROJECT` | pidev-364807 | GCP project ID |
| `GOOGLE_CLOUD_LOCATION` | us-central1 | GCP region |
| `GOOGLE_GENAI_USE_VERTEXAI` | 1 | Use Vertex AI for Gemini |
| `GCS_BUCKET_NAME` | adk-pipeline-orchestrator-bucket | GCS bucket |
| `BQ_DATASET` | discount_pipeline | BigQuery dataset |
| `BQ_TABLE_INPUT` | table1 | Input table name |
| `BQ_TABLE_OUTPUT` | table2 | Output table name |
| `GCS_JSON_INPUT` | inputs/jsonfile1.json | Config file path in bucket |
| `GCS_JSON_OUTPUT` | outputs/json_file2.json | Output file path in bucket |
| `PIPELINE_ROOT` | gs://bucket/pipeline-runs | Pipeline artifacts root |
| `USE_LOCAL_MOCKS` | true | Enable local mock mode |
| `SESSION_DB_URL` | (empty) | PostgreSQL connection string |
| `APP_PASSWORD` | demo123 | Streamlit login password |
| `BACKEND_URL` | http://localhost:8000 | Backend API URL |
