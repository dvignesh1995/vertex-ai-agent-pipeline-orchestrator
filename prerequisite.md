# Prerequisites

---

## 1. Project Objective

The **Vertex Agent Pipeline Orchestrator** is an AI-powered product analysis system on Google Cloud. Users interact with a **Chat UI** (hosted on Cloud Run) that connects to a backend **ADK Agent** (also on Cloud Run) via a Chat API to exchange conversational messages.

The agent, powered by a **Gemini model**, interprets natural language queries, triggers **Vertex AI Pipelines** that process BigQuery data, and returns summarized analytical results — all running as serverless Cloud Run services.

### How It Works

1. **User opens the Chat UI** — a web application running on Cloud Run
2. **Chat UI communicates** with the backend ADK Agent service via Chat API
3. **The agent interprets the query**, extracts parameters (e.g., product names), and invokes its registered tools
4. **A Vertex AI Pipeline job is submitted** — it reads from and writes to BigQuery and GCS
5. **The agent reads results** from BigQuery and GCS, then returns a human-readable summary to the Chat UI
6. *(Optional)* Chat history can be persisted to **Firestore** for session continuity

---

## 2. Technical Architecture

```mermaid
flowchart TB
    %% Elements
    User(("👤 User<br/><small>Web Browser</small>"))
    
    subgraph FRONTEND ["☁️ Google Cloud Run — Frontend"]
        ChatUI["🖥️ Chat UI<br/><small>Cloud Run Service</small>"]
    end

    subgraph BACKEND ["☁️ Google Cloud Run — Backend"]
        Agent["🤖 ADK Agent<br/><small>Cloud Run Service</small>"]
    end

    subgraph AI ["🧠 Google Cloud Vertex AI"]
        Pipeline["⚙️ Vertex AI ML Pipeline Job"]
    end

    subgraph STORAGE ["🗄️ Data Storage Layer"]
        direction LR
        BQ[("🔍 BigQuery<br/><small>Pipeline Results & Analytics</small>")]
        GCS[("📦 Google Cloud Storage<br/><small>Summary Files</small>")]
        FS[("📚 Firestore<br/><small>Chat History <i>(Optional)</i></small>")]
    end

    %% Flow Dynamics
    User -- "HTTPS" --> ChatUI
    ChatUI -- "Chat API" --> Agent
    
    Agent -- "Submit ML Pipeline Job<br/><i>(aiplatform.user)</i>" --> Pipeline
    Agent -. "Read / Write<br/><i>(datastore.user)</i>" .-> FS
    Agent -- "Read Pipeline Results<br/><i>(bigquery.dataViewer)</i>" --> BQ
    Agent -- "Read Summary Files<br/><i>(storage.objectViewer)</i>" --> GCS

    Pipeline -- "Execute & Write Results" --> BQ
    Pipeline -- "Write Summaries" --> GCS

    %% Compact Presentation Scaling
    classDef default font-family:'Roboto', 'Helvetica Neue', Arial, sans-serif,font-size:12px;
    classDef userNode fill:#ffffff,stroke:#4285F4,stroke-width:1.5px,color:#202124,font-weight:600,padding:10px;
    classDef runNode fill:#E8F0FE,stroke:#1A73E8,stroke-width:1.5px,color:#174EA6,font-weight:bold,rx:6,ry:6,padding:8px;
    classDef agentNode fill:#FEF7E0,stroke:#F9AB00,stroke-width:1.5px,color:#B06000,font-weight:bold,rx:6,ry:6,padding:8px;
    classDef vertexNode fill:#FCE8E6,stroke:#EA4335,stroke-width:1.5px,color:#C5221F,font-weight:bold,rx:6,ry:6,padding:8px;
    classDef storageNode fill:#E6F4EA,stroke:#34A853,stroke-width:1.5px,color:#0D652D,font-weight:bold,padding:8px;
    
    class User userNode;
    class ChatUI runNode;
    class Agent agentNode;
    class Pipeline vertexNode;
    class BQ,GCS,FS storageNode;

    style FRONTEND fill:#F8F9FA,stroke:#E8EAED,stroke-width:1.5px,rx:8,ry:8,color:#3C4043,font-weight:bold;
    style BACKEND fill:#F8F9FA,stroke:#E8EAED,stroke-width:1.5px,rx:8,ry:8,color:#3C4043,font-weight:bold;
    style AI fill:#F8F9FA,stroke:#E8EAED,stroke-width:1.5px,rx:8,ry:8,color:#3C4043,font-weight:bold;
    style STORAGE fill:#F8F9FA,stroke:#E8EAED,stroke-width:1.5px,rx:8,ry:8,color:#3C4043,font-weight:bold;
    
    linkStyle default stroke:#80868B,stroke-width:1.5px,color:#5F6368,font-size:11px;
```

---

## 3. Agent Service Account & IAM Roles

A dedicated service account is used to run the ADK Agent on Cloud Run. It follows the **principle of least privilege** — only the permissions strictly required for the agent's function are granted.

| Property | Value |
|---|---|
| **Name** | `agent-service-account` |
| **Email** | `agent-service-account@<PROJECT_ID>.iam.gserviceaccount.com` |
| **Used By** | ADK Agent Service (Cloud Run) |

### Required IAM Roles

| Role | Scope | Purpose |
|---|---|---|
| `roles/bigquery.dataViewer` | Specific dataset / table | **Read-only** access to the product data table in BigQuery |
| `roles/storage.objectViewer` | Specific GCS bucket | **Read-only** access to pipeline results in the designated GCS bucket |
| `roles/aiplatform.user` | Project | Submit and monitor Vertex AI Pipeline jobs; call the Gemini model via Vertex AI |
| `roles/datastore.user` | Project *(optional)* | Read/write chat history to Firestore (only if chat history is enabled) |

> [!IMPORTANT]
> Grant `bigquery.dataViewer` and `storage.objectViewer` at the **resource level** (specific table/bucket), not at the project level. This ensures the agent cannot access any other datasets or buckets in the project.

### Required Google Cloud APIs

The following APIs must be enabled on the GCP project before deployment:

| API | Service | Purpose |
|---|---|---|
| `aiplatform.googleapis.com` | Vertex AI | Pipeline execution + Gemini model access |
| `bigquery.googleapis.com` | BigQuery | Product data queries |
| `run.googleapis.com` | Cloud Run | Hosting Chat UI and Agent services |
| `firestore.googleapis.com` | Firestore | Chat history persistence *(optional)* |
| `cloudbuild.googleapis.com` | Cloud Build | Building and deploying container images |
| `storage.googleapis.com` | Cloud Storage | Pipeline templates + result files |
| `artifactregistry.googleapis.com` | Artifact Registry | Docker image storage |
| `pubsub.googleapis.com` | PubSub | Pipeline completion notifications *(optional)* |

---

## 4. Security & Guardrail Best Practices

### Authentication & Access Control

| Practice | Details |
|---|---|
| **No API Keys** | The agent authenticates to Gemini via Vertex AI using its Cloud Run service account — no API keys are stored or exposed. |
| **IAM-Based Service Auth** | Cloud Run services authenticate to each other and to GCP resources via IAM roles on service accounts. |
| **Remove Unauthenticated Access** | Production deployments should **not** use `--allow-unauthenticated`. Use IAM auth or place services behind Identity-Aware Proxy (IAP). |
| **Resource-Level IAM** | Bind `bigquery.dataViewer` and `storage.objectViewer` to **specific resources**, not at the project level. |

### Principle of Least Privilege

| Practice | Details |
|---|---|
| **Read-Only Data Access** | The agent has `dataViewer` / `objectViewer` — it **cannot** modify or delete BigQuery tables or GCS objects. |
| **Single-Purpose Service Account** | The agent SA is used only by the agent service — not shared with other workloads. |
| **No Wildcard Roles** | Never assign `roles/owner`, `roles/editor`, or broad `*.admin` roles to the agent service account. |

### Agent-Level Guardrails

| Practice | Details |
|---|---|
| **Defined Tool Boundaries** | The agent has a fixed set of registered tools — it cannot execute arbitrary commands or access unregistered resources. |
| **User Confirmation Flows** | Destructive or expensive operations (e.g., running a pipeline) should require explicit user confirmation before execution. |
| **System Instruction Boundaries** | The agent's system prompt scopes it to product analysis tasks — it should refuse unrelated requests. |
| **Error Containment** | All tool functions catch exceptions and return structured error responses instead of crashing the agent. |
| **Retry with Backoff** | Use exponential backoff (e.g., `tenacity` with 3 attempts) for transient failures in HTTP calls and GCP API calls. |

### Data & Network Security

| Practice | Details |
|---|---|
| **Encryption in Transit** | All Cloud Run services enforce HTTPS. Vertex AI and BigQuery API calls use TLS. |
| **Encryption at Rest** | GCP services use Google-managed encryption by default. Use **CMEK** for regulated workloads. |
| **VPC Service Controls** | For production, wrap the project in a VPC Service Control perimeter to prevent data exfiltration. |
| **Cloud Armor** | Place a Cloud Armor WAF policy in front of the Chat UI to protect against DDoS and web attacks. |
| **Audit Logging** | Enable Cloud Audit Logs (Data Access) for BigQuery and GCS to track all data access events. |

### Production Hardening Checklist

- [ ] Remove `--allow-unauthenticated` from all Cloud Run services
- [ ] Enable Identity-Aware Proxy (IAP) or API Gateway for external access
- [ ] Bind IAM roles at resource level (specific BigQuery table, specific GCS bucket)
- [ ] Set up VPC Service Controls perimeter
- [ ] Enable Cloud Audit Logs (Data Access) for BigQuery and GCS
- [ ] Configure Cloud Armor WAF for the Chat UI
- [ ] Set budget alerts and quotas for Vertex AI and BigQuery usage
- [ ] Implement rate limiting on API endpoints
- [ ] Configure Cloud Monitoring alerting for service errors and latency
- [ ] Review and tighten IAM bindings periodically

---

## 5. Implementation Timeline

| Phase | Duration | Activities |
|---|---|---|
| **Phase 1 — Environment Setup** | Week 1 | Enable required GCP APIs; create service accounts and assign IAM roles; provision BigQuery dataset, GCS bucket, and Firestore; set up Artifact Registry repository |
| **Phase 2 — Pipeline Development** | Week 2 | Develop KFP v2 pipeline components (BigQuery query, summary statistics, GCS writer); compile and upload pipeline template to GCS; validate pipeline execution on Vertex AI |
| **Phase 3 — Agent Development** | Week 3 | Build ADK Agent with Gemini model integration; implement tool functions (submit pipeline, check status, read results); define system instructions and guardrails; test agent locally with ADK dev server |
| **Phase 4 — Chat UI Development** | Week 3–4 | Develop Chat UI frontend (HTML/CSS/JS); build Chat API backend (FastAPI); integrate Chat UI with ADK Agent service; implement optional Firestore chat history |
| **Phase 5 — Cloud Run Deployment** | Week 4 | Containerize all services (Dockerfiles); deploy Pipeline Executor, Agent, and Chat UI to Cloud Run; configure environment variables and service account bindings; end-to-end smoke test on Cloud Run |
| **Phase 6 — Security Hardening** | Week 5 | Remove unauthenticated access; configure IAP or API Gateway; apply resource-level IAM bindings; enable audit logging and Cloud Monitoring alerts |
| **Phase 7 — UAT (User Acceptance Testing)** | Week 5–6 | Validate end-to-end user flows with stakeholders; test natural language queries across multiple product scenarios; verify agent guardrails (out-of-scope queries, error handling); confirm pipeline results accuracy against BigQuery source data; review audit trail in Firestore and Cloud Logging |
| **Phase 8 — Go-Live & Handover** | Week 6 | Final production sign-off; documentation handover (runbooks, troubleshooting guide); enable monitoring dashboards and alerting; stakeholder demo and training |
