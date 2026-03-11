# ---- Build Stage ----
FROM python:3.11-slim AS builder

WORKDIR /build

COPY requirements.txt .
RUN pip install --no-cache-dir --prefix=/install -r requirements.txt

# ---- Runtime Stage ----
FROM python:3.11-slim

WORKDIR /app

# Copy installed packages from builder
COPY --from=builder /install /usr/local

# ADK web scans AGENTS_DIR for subdirectories that are Python packages.
# Each subdirectory must contain __init__.py + agent.py (with root_agent).
# So we place our agent code inside /app/agent/ — the directory name
# becomes the agent identifier that ADK discovers.
COPY __init__.py ./agent/__init__.py
COPY agent.py    ./agent/agent.py
COPY tools.py    ./agent/tools.py

# Cloud Run injects PORT env var (default 8080)
ENV PORT=8080

EXPOSE 8080

# adk web serves the parent directory; it discovers /app/agent/ as a package
CMD ["adk", "web", "--host", "0.0.0.0", "--port", "8080", "--no-reload"]
