# Architecture & Design

A detailed technical reference for the **Vertex Agent Pipeline Orchestrator** — explaining how every component works, how data flows end-to-end, and the design decisions behind the system.

---

## System Architecture


### Mermaid flowchart: Scenario Planner Agent (ADK) with tools + confirmations
```mermaid
flowchart TD
  %% UI and Agent
  UI["🧑‍💻 Chatbot UI<br/>(Cloud Run)"]:::ui -->|user message| Agent["🤖 Agent (Vertex ADK)<br/>(Cloud Run)"]:::agent

  %% Initial summary fetch & display
  Agent --> |call| GetSummaryTool["🧰 tool: get_gcs_summary()<br/>(reads summary JSON from GCS)"]:::tool
  GetSummaryTool --> Summary["📄 Display: Optimizer Summary<br/>(summary.json from GCS)"]:::data

  %% User choice after summary
  Summary --> Choice{"🔀 What would you like to do?"}:::decision
  Choice --> |Option 2: Detailed plan| ConfirmFetch{"❗ Confirm fetch detailed plan?"}:::confirm
  Choice --> |Option 1: Scenario planner| ConfirmPlanner{"❗ Confirm enter scenario planner?"}:::confirm

  %% Option 2 path (detailed plan)
  ConfirmFetch -->|User confirms| FetchBQTool["🧰 tool: fetch_bigquery_table()<br/>(fixed optimized-table)"]:::tool
  ConfirmFetch -->|User cancels| CanceledFetch["✋ Action canceled — back to summary"]:::human
  FetchBQTool --> FormatDetail["🧾 Agent formats detailed plan"]:::proc
  FormatDetail --> UI

  %% Option 1 path (scenario planner)
  ConfirmPlanner -->|User confirms| FetchProductsTool["🧰 tool: fetch_products_from_bq()"]:::tool
  ConfirmPlanner -->|User cancels| CanceledPlanner["✋ Action canceled — back to summary"]:::human
  FetchProductsTool --> ProductList["📋 Display product list for constraints"]:::data
  ProductList --> UserSetsConstraints["🛠️ User sets constraints (UI)"]:::human
  UserSetsConstraints --> PrepareParams["⚙️ Agent validates & prepares params"]:::proc

  %% Before running optimizer: final confirmation
  PrepareParams --> ConfirmRun{"❗ Confirm run optimizer with these constraints?"}:::confirm
  ConfirmRun -->|User confirms| RunPipelineTool["🧰 tool: run_optimizer_pipeline(params)<br/>(submit Vertex AI pipeline)"]:::tool
  ConfirmRun -->|User cancels| CanceledRun["✋ Run canceled — back to constraints"]:::human

  %% Pipeline execution & monitoring
  RunPipelineTool --> Vertex["🔁 Vertex AI Pipeline (optimizer)"]:::cloud
  Vertex --> |writes detailed plan| BQ["💾 BigQuery (optimized plan table)"]:::data
  Vertex --> |writes summary| GCS["🗂️ GCS (summary.json)"]:::data
  Vertex --> |job id| CheckStatusTool["🧰 tool: check_pipeline_status(job_id)"]:::tool
  CheckStatusTool --> StatusPoll{"⏳ Poll until pipeline completes"}:::proc
  StatusPoll --> |completed| GetSummaryTool

  %% Styling & legend
  classDef ui fill:#f0f9ff,stroke:#2b7bb9,stroke-width:2px,color:#03396c;
  classDef agent fill:#fff4e6,stroke:#ff8c42,stroke-width:2px,color:#7a2f00;
  classDef tool fill:#f7f7f7,stroke:#9b59b6,stroke-width:2px,color:#3d1451,stroke-dasharray: 4 2;
  classDef cloud fill:#e8f5e9,stroke:#2e7d32,stroke-width:2px,color:#145214;
  classDef data fill:#fff0f6,stroke:#c2185b,stroke-width:2px,color:#6a0036;
  classDef confirm fill:#fffbea,stroke:#f39c12,stroke-width:2px,color:#7a4a00,stroke-dasharray: 2 2;
  classDef decision fill:#ffffff,stroke:#6c757d,stroke-width:2px,color:#2b2b2b,shape:diamond;
  classDef human fill:#f2f6ff,stroke:#1e88e5,stroke-width:2px,color:#063970;
  classDef proc fill:#f0fff4,stroke:#28a745,stroke-width:2px,color:#073b16;

  %% Assign classes to nodes
  class GetSummaryTool,FetchBQTool,FetchProductsTool,RunPipelineTool,CheckStatusTool tool;
  class Vertex cloud;
  class UI agent;
  class Agent agent;
  class Summary,ProductList,BQ,GCS,FormatDetail,PrepareParams,Summary data;
  class ConfirmFetch,ConfirmPlanner,ConfirmRun confirm;
  class Choice decision;
  class UserSetsConstraints,CanceledPlanner,CanceledRun,CanceledFetch human;
  class StatusPoll,FormatDetail,PrepareParams proc;
```


```mermaid
flowchart TB
    subgraph User
        U["👤 User"]
    end

    subgraph "Cloud Run"
        A["🤖 ADK Agent Service<br/>Gemini 2.0 Flash"]
        PE["⚙️ Pipeline Executor<br/>FastAPI"]
    end

    subgraph "Vertex AI"
        VP["📊 Vertex AI Pipeline<br/>KFP v2"]
    end

    subgraph "Data & Storage"
        BQ[("BigQuery<br/>demo_product_agent.products")]
        GCS["☁️ Cloud Storage<br/>Pipeline Results"]
        FS[("Firestore<br/>Session State")]
    end

    subgraph "Messaging (Optional)"
        PS["📨 PubSub<br/>Completion Events"]
    end

    U -->|"Natural language query"| A
    A -->|"POST /run_pipeline"| PE
    A -->|"GET /pipeline_status"| PE
    PE -->|"Submit PipelineJob"| VP
    PE -->|"Read/Write sessions"| FS
    VP -->|"Query products"| BQ
    VP -->|"Write results"| GCS
    PE -->|"Read summary.json"| GCS
    VP -.->|"Completion event"| PS
    A -->|"Summarized results"| U

    style A fill:#4285F4,stroke:#1a73e8,color:#fff
    style PE fill:#34A853,stroke:#188038,color:#fff
    style VP fill:#FBBC04,stroke:#f9ab00,color:#000
    style BQ fill:#EA4335,stroke:#c5221f,color:#fff
    style GCS fill:#4285F4,stroke:#1a73e8,color:#fff
    style FS fill:#FF6D01,stroke:#e65100,color:#fff
    style PS fill:#9C27B0,stroke:#7b1fa2,color:#fff
```

---

## End-to-End Workflow

The following sequence diagram shows the exact flow of a single user request from start to finish:

```mermaid
sequenceDiagram
    actor User
    participant Agent as ADK Agent<br/>(Cloud Run)
    participant Gemini as Gemini 2.0 Flash
    participant Executor as Pipeline Executor<br/>(Cloud Run)
    participant Firestore
    participant VertexAI as Vertex AI Pipeline
    participant BigQuery
    participant GCS as Cloud Storage

    User->>Agent: "Run product analysis for alpha-toothpaste and beta-soap"
    Agent->>Gemini: Send user message + tool definitions
    Gemini-->>Agent: Function call: run_product_pipeline(["alpha-toothpaste", "beta-soap"])

    Agent->>Executor: POST /run_pipeline { products, request_id }
    Executor->>VertexAI: Submit PipelineJob (product_pipeline.json)
    Executor->>Firestore: Save session { request_id, job_id, status: PENDING }
    Executor-->>Agent: { request_id, job_id, status: PENDING }

    Agent->>Gemini: Tool result: pipeline triggered
    Gemini-->>Agent: Function call: check_pipeline_status(request_id)

    Agent->>Executor: GET /pipeline_status/{request_id}
    Executor->>Firestore: Lookup session by request_id
    Executor->>VertexAI: Query PipelineJob state

    Note over VertexAI,GCS: Pipeline executes 3 steps in sequence

    VertexAI->>BigQuery: Step 1: Query products WHERE name IN (...)
    BigQuery-->>VertexAI: Filtered rows
    VertexAI->>VertexAI: Step 2: Compute summary statistics
    VertexAI->>GCS: Step 3: Write summary.json + filtered_results.csv

    Executor->>GCS: Read summary.json
    Executor-->>Agent: { status: COMPLETED, summary: {...} }

    Agent->>Gemini: Tool result: completed with summary
    Gemini-->>Agent: "Products: 2, Avg price: $1.49, Total stock: 340"
    Agent-->>User: Formatted results
```

---

## Component Details

### 1. ADK Agent Service

| Property | Value |
|---|---|
| **Framework** | Google Agent Development Kit (ADK) |
| **Model** | Gemini 2.0 Flash |
| **Runtime** | Cloud Run |
| **Port** | 8080 |
| **Dockerfile CMD** | `adk web --host 0.0.0.0 --port 8080 --no-reload` |

The agent is defined in `agent/agent.py` using the ADK `Agent` class. It has two registered tools:

- **`run_product_pipeline(products)`** — Takes a list of product name strings, generates a UUID request ID, and calls `POST /run_pipeline` on the Pipeline Executor.
- **`check_pipeline_status(request_id)`** — Polls `GET /pipeline_status/{request_id}` to check whether the Vertex AI Pipeline has finished.

The agent's system instruction tells Gemini to:
1. Extract product names from the user's natural language query
2. Call `run_product_pipeline` with those names
3. Poll `check_pipeline_status` until the pipeline completes or fails
4. Present the numerical results clearly

#### ADK Agent Discovery

The ADK `adk web` command scans its working directory for **subdirectories** that are Python packages (contain `__init__.py` + `agent.py` with a `root_agent` variable). The Dockerfile places agent files into `/app/agent/`:

```
/app/                 ← WORKDIR (adk web scans this)
  agent/              ← discovered as a Python package
    __init__.py       ← marks it as a package
    agent.py          ← contains root_agent = Agent(...)
    tools.py          ← tool implementations
```

#### Vertex AI Integration

The agent uses `GOOGLE_GENAI_USE_VERTEXAI=TRUE` to route Gemini API calls through Vertex AI instead of AI Studio. This allows authentication via the Cloud Run service account instead of requiring an API key.

---

### 2. Pipeline Executor Service

| Property | Value |
|---|---|
| **Framework** | FastAPI |
| **Runtime** | Cloud Run |
| **Port** | 8080 |
| **Endpoints** | `POST /run_pipeline`, `GET /pipeline_status/{id}`, `GET /health` |

The Pipeline Executor is a stateless FastAPI microservice that bridges the agent and Vertex AI Pipelines.

#### `POST /run_pipeline`

```mermaid
flowchart LR
    A[Validate request] --> B[Submit PipelineJob]
    B --> C[Save to Firestore]
    C --> D[Return job_id + PENDING]
```

1. Validates that all env vars (`PROJECT_ID`, `REGION`, `PIPELINE_BUCKET`, `PIPELINE_TEMPLATE_URI`) are set
2. Calls `aiplatform.PipelineJob().submit()` with the compiled KFP template and product parameters
3. Saves the session (request_id → job_id mapping) to Firestore
4. Returns the job ID and `PENDING` status

#### `GET /pipeline_status/{request_id}`

```mermaid
flowchart LR
    A[Lookup Firestore session] --> B[Query Vertex AI job state]
    B --> C{State?}
    C -->|SUCCEEDED| D[Read summary.json from GCS]
    C -->|RUNNING| E[Return RUNNING]
    C -->|FAILED| F[Return FAILED]
    D --> G[Return COMPLETED + summary]
```

1. Looks up the Firestore document to find the pipeline `job_id`
2. Queries Vertex AI for the current `PipelineState` enum
3. Maps the enum to a human-readable status using `_map_pipeline_state()`
4. If `COMPLETED`, reads `summary.json` from GCS and includes it in the response

#### Pipeline State Mapping

The Vertex AI `PipelineState` enum uses string names like `PIPELINE_STATE_SUCCEEDED`. The mapping:

| Vertex AI State | Mapped Status |
|---|---|
| `PIPELINE_STATE_UNSPECIFIED` | PENDING |
| `PIPELINE_STATE_QUEUED` | PENDING |
| `PIPELINE_STATE_PENDING` | PENDING |
| `PIPELINE_STATE_RUNNING` | RUNNING |
| `PIPELINE_STATE_SUCCEEDED` | COMPLETED |
| `PIPELINE_STATE_FAILED` | FAILED |
| `PIPELINE_STATE_CANCELLING` | RUNNING |
| `PIPELINE_STATE_CANCELLED` | CANCELLED |
| `PIPELINE_STATE_PAUSED` | PAUSED |

---

### 3. Vertex AI Pipeline (KFP v2)

The pipeline is defined in `pipelines/product_pipeline.py` using the KFP v2 DSL and compiled to `product_pipeline.json` by `pipelines/compile_pipeline.py`.

#### Pipeline Steps

```mermaid
flowchart TD
    A["Step 1: Query BigQuery Products<br/><i>Filter by product names</i>"] --> B["Step 2: Generate Summary Statistics<br/><i>Count, avg price, total stock</i>"]
    B --> C["Step 3: Write Results to GCS<br/><i>summary.json + filtered_results.csv</i>"]

    style A fill:#EA4335,stroke:#c5221f,color:#fff
    style B fill:#FBBC04,stroke:#f9ab00,color:#000
    style C fill:#4285F4,stroke:#1a73e8,color:#fff
```

| Step | Input | Output | Description |
|---|---|---|---|
| **Query BigQuery** | Product names list | Filtered DataFrame | Runs `SELECT * FROM products WHERE product_name IN (...)` |
| **Generate Summary** | Filtered DataFrame | Summary dict | Computes `product_count`, `avg_price`, `total_stock`, lists of `products` and `categories` |
| **Write to GCS** | Summary + DataFrame | GCS files | Writes `{request_id}/summary.json` and `{request_id}/filtered_results.csv` |

#### Pipeline Parameters

| Parameter | Type | Description |
|---|---|---|
| `project_id` | string | GCP project |
| `pipeline_bucket` | string | GCS bucket for results |
| `product_list` | list[str] | Product names to filter |
| `request_id` | string | Unique request identifier |

---

### 4. Data Layer

#### BigQuery Table

**Dataset:** `demo_product_agent`  
**Table:** `products`

| Column | Type | Description |
|---|---|---|
| `product_id` | INTEGER | Unique product identifier |
| `product_name` | STRING | Hyphenated product name (e.g., `alpha-toothpaste`) |
| `category` | STRING | Product category |
| `price` | FLOAT | Unit price |
| `stock` | INTEGER | Current stock count |
| `last_updated` | DATE | Last update timestamp |

The table is seeded with 10 demo products via `infra/bigquery_setup.sql` using an idempotent `MERGE` statement.

#### Firestore

**Collection:** `agent_sessions`

Each document tracks one pipeline request:

```json
{
  "session_id": "uuid",
  "user_request": "Analyse products: alpha-toothpaste, beta-soap",
  "request_id": "uuid",
  "pipeline_job_id": "projects/.../pipelineJobs/...",
  "pipeline_status": "COMPLETED",
  "timestamp": "2026-03-10T10:47:29.123Z"
}
```

#### Cloud Storage

Pipeline results are written to `gs://{PIPELINE_BUCKET}/{request_id}/`:

- **`summary.json`** — Structured summary (product count, avg price, total stock)
- **`filtered_results.csv`** — Raw filtered product data

---

### 5. IAM & Security Model

```mermaid
flowchart LR
    subgraph "Service Accounts"
        ASA["agent-service-account"]
        PSA["pipeline-service-account"]
        CSA["Compute Engine SA"]
    end

    subgraph "Resources"
        CR["Cloud Run"]
        FS["Firestore"]
        VP["Vertex AI"]
        BQ["BigQuery"]
        GCS["Cloud Storage"]
        AR["Artifact Registry"]
    end

    ASA -->|"run.invoker"| CR
    ASA -->|"datastore.user"| FS
    ASA -->|"aiplatform.user"| VP

    PSA -->|"aiplatform.user"| VP
    PSA -->|"bigquery.user + jobUser"| BQ
    PSA -->|"storage.objectAdmin"| GCS
    PSA -->|"datastore.user"| FS

    CSA -->|"artifactregistry.writer"| AR
    CSA -->|"logging.logWriter"| CR
    CSA -->|"storage.objectAdmin"| GCS

    style ASA fill:#4285F4,stroke:#1a73e8,color:#fff
    style PSA fill:#34A853,stroke:#188038,color:#fff
    style CSA fill:#FBBC04,stroke:#f9ab00,color:#000
```

| Service Account | Permissions | Purpose |
|---|---|---|
| `agent-service-account` | `run.invoker`, `datastore.user`, `aiplatform.user` | Invoke Cloud Run, access Firestore, call Gemini via Vertex AI |
| `pipeline-service-account` | `aiplatform.user`, `bigquery.user`, `bigquery.dataViewer`, `bigquery.jobUser`, `storage.objectAdmin`, `datastore.user` | Submit pipelines, query BigQuery, write GCS, access Firestore |
| Compute Engine default SA | `artifactregistry.writer`, `logging.logWriter`, `storage.objectAdmin` | Used by Cloud Build in newer GCP projects |

> **Principle of least privilege:** The agent cannot access BigQuery directly — it must go through the pipeline. Data access is separated from orchestration.

---

## Environment Variables

### Pipeline Executor

| Variable | Description | Example |
|---|---|---|
| `PROJECT_ID` | GCP project ID | `my-project` |
| `REGION` | GCP region | `us-central1` |
| `PIPELINE_BUCKET` | GCS bucket for results | `my-project-pipeline-results` |
| `PIPELINE_TEMPLATE_URI` | GCS path to compiled pipeline | `gs://bucket/pipelines/product_pipeline.json` |

### Agent Service

| Variable | Description | Example |
|---|---|---|
| `PROJECT_ID` | GCP project ID | `my-project` |
| `REGION` | GCP region | `us-central1` |
| `PIPELINE_EXECUTOR_URL` | Pipeline Executor service URL | `https://pipeline-executor-xxx.run.app` |
| `GOOGLE_CLOUD_PROJECT` | Required by ADK for Vertex AI | `my-project` |
| `GOOGLE_CLOUD_LOCATION` | Required by ADK for Vertex AI | `us-central1` |
| `GOOGLE_GENAI_USE_VERTEXAI` | Route Gemini through Vertex AI | `TRUE` |

---

## Technology Stack

| Component | Technology | Purpose |
|---|---|---|
| Agent Framework | Google ADK (Agent Development Kit) | Agent orchestration with tool calling |
| LLM | Gemini 2.0 Flash (via Vertex AI) | Natural language understanding + tool invocation |
| Pipeline Orchestration | Vertex AI Pipelines (KFP v2) | Data processing workflow execution |
| API Layer | FastAPI + Uvicorn | Pipeline executor REST API |
| Compute | Cloud Run | Serverless container hosting |
| Data Warehouse | BigQuery | Product data storage + SQL queries |
| Object Storage | Cloud Storage (GCS) | Pipeline templates + results |
| Session Store | Firestore (Native Mode) | Request tracking + audit trail |
| Messaging | PubSub (optional) | Pipeline completion notifications |
| Container Registry | Artifact Registry | Docker image storage |

---

## BigQuery Sample Data

The setup script loads 10 demo products:

| product_id | product_name | category | price | stock | last_updated |
|---|---|---|---|---|---|
| 1 | alpha-toothpaste | oral-care | 1.29 | 200 | 2026-03-01 |
| 2 | beta-soap | personal-care | 1.69 | 140 | 2026-03-01 |
| 3 | gamma-shampoo | hair-care | 3.49 | 85 | 2026-02-28 |
| 4 | delta-conditioner | hair-care | 4.29 | 60 | 2026-02-28 |
| 5 | epsilon-lotion | skin-care | 5.99 | 110 | 2026-03-02 |
| 6 | zeta-sunscreen | skin-care | 7.49 | 75 | 2026-03-02 |
| 7 | eta-mouthwash | oral-care | 2.99 | 180 | 2026-03-01 |
| 8 | theta-deodorant | personal-care | 3.99 | 95 | 2026-02-27 |
| 9 | iota-face-wash | skin-care | 4.49 | 130 | 2026-03-03 |
| 10 | kappa-hand-cream | skin-care | 2.79 | 160 | 2026-03-03 |

---

## Error Handling & Resilience

- **HTTP retries:** Both the agent tools (`tools.py`) and the executor (`main.py`) use `tenacity` with exponential backoff (3 attempts)
- **Graceful errors:** All tool functions catch exceptions and return structured error dicts instead of crashing the agent
- **Idempotent setup:** BigQuery seed data uses `MERGE` instead of `INSERT` to prevent duplicates on re-run
- **Pipeline state sync:** Firestore is updated on every status check to maintain an audit trail
