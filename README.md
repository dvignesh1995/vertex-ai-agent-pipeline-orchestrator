# Vertex Agent Pipeline Orchestrator

An AI-powered product analysis system on Google Cloud. An ADK agent (Gemini 2.0 Flash) interprets natural language queries, triggers a Vertex AI Pipeline that processes BigQuery data, and returns summarized results — all deployed as serverless Cloud Run services.

> **For detailed architecture, workflow diagrams, and component documentation, see [ARCHITECTURE.md](ARCHITECTURE.md).**

---

## Quick Start

### Prerequisites

- **Google Cloud SDK** (`gcloud`) installed and authenticated
- **Python 3.11+** installed
- A GCP project with billing enabled

### Step 1: Set Your GCP Project

```powershell
gcloud auth login
gcloud config set project YOUR_PROJECT_ID
```

### Step 2: Provision GCP Infrastructure

```powershell
.\infra\setup_gcp.ps1
```

This script will:

- Enable all required APIs (Vertex AI, BigQuery, Cloud Run, Firestore, Cloud Build, Artifact Registry, etc.)
- Create an Artifact Registry Docker repository (`cloud-run-images`)
- Create a GCS bucket for pipeline results
- Create BigQuery dataset with 10 demo product rows
- Initialize Firestore in native mode
- Create a PubSub topic for completion events
- Create and configure two service accounts (`agent-service-account`, `pipeline-service-account`)
- Enable the Compute Engine default SA (required for Cloud Build in newer projects)
- Grant all necessary IAM roles

### Step 3: Install Local Dependencies

```powershell
pip install kfp==2.11.*
```

### Step 4: Deploy Services

```powershell
.\infra\deploy_services.ps1
```

This script will:

- Compile the KFP v2 pipeline → `product_pipeline.json`
- Upload the pipeline template to GCS
- Build and deploy **pipeline-executor** to Cloud Run (via `gcloud run deploy --source`)
- Build and deploy **agent-service** to Cloud Run with Vertex AI environment variables
- Print both service URLs

### Step 5: Use the Agent

Open the Agent Service URL printed in the previous step. In the ADK web UI:

1. Select **"agent"** from the dropdown
2. Type a query:
   > Run product analysis for alpha-toothpaste and beta-soap
3. The agent will trigger the pipeline, poll for status, and return results:
   > Products analyzed: 2 | Average price: $1.49 | Total stock: 340

---

## Project Structure

```
vertex-agent-pipeline-orchestrator/
├── infra/
│   ├── setup_gcp.ps1             # GCP resource provisioning
│   ├── deploy_services.ps1       # Cloud Run deployment
│   └── bigquery_setup.sql        # Dataset + table + sample data
├── pipelines/
│   ├── product_pipeline.py       # KFP v2 pipeline definition
│   └── compile_pipeline.py       # Compile pipeline → JSON
├── services/
│   └── pipeline_executor/
│       ├── main.py               # FastAPI: /run_pipeline + /pipeline_status
│       ├── requirements.txt
│       └── Dockerfile
├── agent/
│   ├── __init__.py               # Required by ADK for agent discovery
│   ├── agent.py                  # ADK agent with Gemini 2.0 Flash
│   ├── tools.py                  # Tool implementations (HTTP → Executor)
│   ├── requirements.txt
│   └── Dockerfile
├── tests/
│   ├── test_pipeline.py          # Pipeline component unit tests
│   └── test_agent_tools.py       # Agent tool unit tests
├── ARCHITECTURE.md               # Detailed architecture & design docs
├── .gitignore
└── README.md
```

---

## Testing

### Run Unit Tests

```powershell
pip install pytest pandas httpx
python -m pytest tests\ -v
```

### Test Pipeline Executor Directly

**Trigger a pipeline:**

```powershell
Invoke-RestMethod -Method POST -Uri "https://EXECUTOR_URL/run_pipeline" `
  -ContentType "application/json" `
  -Body '{"products": ["alpha-toothpaste", "beta-soap"], "request_id": "test-001"}'
```

**Check pipeline status:**

```powershell
Invoke-RestMethod -Uri "https://EXECUTOR_URL/pipeline_status/test-001"
```

**Health check:**

```powershell
Invoke-RestMethod -Uri "https://EXECUTOR_URL/health"
# → { status: "healthy", service: "pipeline-executor" }
```

---

## Local Development

```powershell
# Terminal 1: Start the Pipeline Executor
$env:PROJECT_ID = "YOUR_PROJECT_ID"
$env:REGION = "us-central1"
$env:PIPELINE_BUCKET = "YOUR_PROJECT_ID-pipeline-results"
$env:PIPELINE_TEMPLATE_URI = "gs://YOUR_PROJECT_ID-pipeline-results/pipelines/product_pipeline.json"
cd services\pipeline_executor
pip install -r requirements.txt
python main.py

# Terminal 2: Start the Agent
$env:PIPELINE_EXECUTOR_URL = "http://localhost:8080"
$env:GOOGLE_CLOUD_PROJECT = "YOUR_PROJECT_ID"
$env:GOOGLE_CLOUD_LOCATION = "us-central1"
$env:GOOGLE_GENAI_USE_VERTEXAI = "TRUE"
cd agent
pip install -r requirements.txt
adk web
```

---

## License

This project is provided as-is for demonstration purposes.
