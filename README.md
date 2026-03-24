# ADK Agent Pipeline Orchestrator

A POC demonstrating Google Cloud Vertex AI ADK Agent orchestrating a Vertex AI Pipeline for FMCG product discount selection. An AI agent built with `google.adk` (Gemini 2.0 Flash) interacts with users via a Streamlit chatbot, validates discount inputs, triggers a data pipeline, and presents results.

## Architecture

```mermaid
graph TB
    subgraph "Cloud Run"
        FE[Streamlit Frontend<br/>Password Protected]
        BE[FastAPI Backend<br/>ADK Agent]
    end

    subgraph "Data & Storage"
        BQ1[(BigQuery table1<br/>Product Discount Options)]
        BQ2[(BigQuery table2<br/>Selected Discounts)]
        GCS[GCS Bucket<br/>jsonfile1 / json_file2]
    end

    subgraph "Compute"
        VAI[Vertex AI Pipeline<br/>Discount Selector]
    end

    DB[(Cloud SQL PostgreSQL<br/>Session Management)]

    FE -->|HTTP/SSE| BE
    BE -->|Sessions| DB
    BE -->|Submit Pipeline| VAI
    BE -->|Read/Write| GCS
    VAI -->|Read| BQ1
    VAI -->|Write| BQ2
    VAI -->|Write| GCS
```

## Agent Workflow

```mermaid
sequenceDiagram
    actor User
    participant Agent
    participant Pipeline as Vertex AI Pipeline
    participant Storage as GCS / BigQuery

    User->>Agent: Login & Start Chat
    Agent->>Storage: Read jsonfile1 (discount constraints)
    Agent->>User: "Accepted range: 5%-25%"

    User->>Agent: Overall discount: 15%
    Agent->>Agent: Validate input
    Agent->>User: "Any per-product overrides?"

    User->>Agent: "BEV001: 20%, SNK001: 5%"
    Agent->>Agent: Validate overrides
    Agent->>User: "Confirm: 15% overall, BEV001=20%, SNK001=5%?"

    User->>Agent: "Yes, run it"
    Agent->>Pipeline: Submit discount pipeline
    Pipeline->>Storage: Read table1, Write table2 + json_file2
    Pipeline->>Agent: Status: SUCCEEDED

    Agent->>Storage: Read json_file2
    Agent->>User: Display results table + summary
    Agent->>User: "Run again with different discounts?"
```

## Quick Start

### Prerequisites
- Python 3.11+
- Google Cloud SDK (`gcloud`) authenticated
- GCP project `pidev-364807` with billing enabled

### Local Development (Mock Mode)

```powershell
# 1. Create virtual environment
.\scripts\setup_venv.ps1

# 2. Activate venv
.\venv\Scripts\Activate.ps1

# 3. Copy and configure environment
cp .env.example .env
# Edit .env: set USE_LOCAL_MOCKS=true

# 4. Run tests
python -m pytest tests/ -v

# 5. Start locally (backend + frontend)
.\scripts\run_local.ps1
# Open http://localhost:8501 (password: demo123)
```

### GCP Deployment

```powershell
# 1. Setup GCP infrastructure
.\scripts\setup_gcp_infra.ps1

# 2. Seed data
.\scripts\seed_bigquery.ps1
.\scripts\seed_gcs.ps1

# 3. Update .env with real values (USE_LOCAL_MOCKS=false)

# 4. Deploy to Cloud Run
.\scripts\deploy_cloud_run.ps1
```

## Tech Stack

| Component | Technology |
|-----------|-----------|
| Agent Framework | Google ADK (`google.adk.agents.Agent`) |
| LLM Model | Gemini 2.0 Flash |
| Frontend | Streamlit (Cloud Run) |
| Backend API | FastAPI + Uvicorn (Cloud Run) |
| Pipeline | Vertex AI Pipelines (KFP v2) |
| Data Warehouse | BigQuery |
| Object Storage | Google Cloud Storage |
| Session DB | Cloud SQL (PostgreSQL) |

## Project Structure

```
├── discount_agent/       # ADK agent package (prompt, tools, agent definition)
├── pipeline/             # Vertex AI KFP pipeline (components, definition)
├── backend/              # FastAPI backend serving the agent
├── frontend/             # Streamlit chatbot dashboard
├── scripts/              # PowerShell setup & deployment scripts
├── data/                 # Seed data for BigQuery and GCS
└── tests/                # Unit and integration tests
```
