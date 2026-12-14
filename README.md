# MetaGuard AI

**Independent reliability engineering lab — detect, diagnose, recover, verify.** Inspired by large-scale social platforms. Not affiliated with Meta, Instagram, or WhatsApp. All faults and service metrics are synthetic; this project never connects to their production systems.

## Quick start (Python 3.12 or 3.13)

```bash
python -m venv .venv
source .venv/bin/activate       # macOS / Linux
# Windows PowerShell: .venv\Scripts\Activate.ps1
python -m pip install -r requirements-dev.txt
python -m uvicorn metaguard.app:app --host 127.0.0.1 --port 8000
```

Open **http://127.0.0.1:8000**. The built-in dashboard needs no Node.js, LLM credentials or external service. Use a single Uvicorn worker; state is in memory. Swagger: http://127.0.0.1:8000/docs.

### Demonstrate an incident

1. Confirm five components are healthy: feed, chat, social, gateway, database.
2. Select `gateway` → `Dependency outage` → **Inject simulated failure**.
3. Observe four degraded components, a SEV-1 incident, increased errors and a gateway-first hypothesis.
4. Review evidence, click **Approve sandbox recovery**, and confirm failover.
5. After three healthy samples (approximately four seconds after the first recovery sample), the incident is resolved and displays measured elapsed recovery time.
6. Repeat with `feed / bad_deploy` (rollback), `database / latency` (failover), or `chat / overload` (scale).

Recovery changes internal lab state only; it does not restart processes, change Kubernetes replicas or alter DNS, routing or databases. `/demo/feed`, `/demo/chat` and `/demo/social` return actual HTTP responses according to modeled error probability, but those requests are not the source of synthetic telemetry. Restarting clears experiment history.

## Architecture

```mermaid
flowchart TD
    F[Feed model] --> G[Gateway model]
    C[Chat model] --> G
    S[Social model] --> G
    F --> D[Database model]
    C --> D
    S --> D
    G --> T[Synthetic telemetry]
    D --> T
    F --> T
    C --> T
    S --> T
    T --> P[Prometheus / Grafana]
    T --> M[Isolation Forest + material threshold]
    M --> R[Topology-aware ranking]
    R --> U[Dashboard / explicit approval]
    U --> A[Allowlisted sandbox recovery]
    A --> V[Three healthy samples]
    V --> T
    R -. optional .-> L[Read-only LangGraph / local LLM narration]
```

A single FastAPI process hosts five logical service models. A deterministic generator emits synthetic request counts, errors, modeled p95 latency and utilization. Isolation Forest is trained on 500 seeded healthy examples, with a material threshold to suppress harmless outliers. Dependency-aware ranking combines downstream impact, error rate, latency and utilization. Ranking values are not probabilities. Hypotheses are heuristics, not independently verified causes.

| Component | Implementation |
|---|---|
| Backend/API | Python, FastAPI, Pydantic |
| Dashboard | Built-in JavaScript UI; optional React/Vite alternative |
| Anomaly detection | scikit-learn Isolation Forest |
| Diagnosis | Topology-aware deterministic ranking |
| Recovery | Explicit approval, simulation-only allowlist, verification |
| Metrics | Prometheus client + optional Prometheus/Grafana stack |
| Events | Structured in-memory events |
| Tracing | Optional OpenTelemetry HTTP instrumentation, console export |
| AI narration | Optional LangGraph + local OpenAI-compatible LLM |
| Infrastructure | Docker, Compose, local Kubernetes deployment manifest |
| CI | GitHub Actions, pytest, JavaScript checks, React build |

## Docker Compose (optional)

```bash
docker compose up --build
```

Dashboard: http://localhost:8000; Prometheus: http://localhost:9090; Grafana: http://localhost:3000. Grafana local demo credentials: `admin` / `local-demo-only`. Set `GRAFANA_PASSWORD` before launch to override. Provisioned dashboard: **MetaGuard AI | Synthetic Reliability Lab**. Host ports bind to loopback only. Stop with `docker compose down`. First build requires network access.

## Optional React dashboard

Keep Python running on port 8000. In a second terminal:

```bash
cd frontend
npm install
npm run dev
```

Open the local URL printed by Vite (normally http://127.0.0.1:5173). API requests are proxied to FastAPI. `npm run build` creates a frontend bundle; `npm run preview` previews it with the same proxy. The default Python dashboard remains usable without this build. The npm lockfile is not included because registry access was unavailable during creation; generate and commit it with `npm install` before using `npm ci`.

## Optional local LLM / LangGraph

```bash
pip install -r requirements-ai.txt
python -m metaguard.ai
# With an already-running local compatible model endpoint:
python -m metaguard.ai --llm-url http://127.0.0.1:11434/v1/chat/completions --model qwen3:8b
```

This separate CLI demo creates a gateway outage, runs a two-node graph (deterministic summary and optional narration), and prints the summary. It does not control the live dashboard session. The LLM call is opt-in, local-only, time-limited and has no tools or recovery authority. Model text is unverified. No cloud API key needed.

## Optional OpenTelemetry traces

```bash
pip install -r requirements-tracing.txt
METAGUARD_TRACING=1 python -m uvicorn metaguard.app:app --host 127.0.0.1 --port 8000
```

PowerShell: set `$env:METAGUARD_TRACING='1'` before Uvicorn. Instruments actual API requests and exports traces to the server console; synthetic requests are not actual spans.

## Local Kubernetes sandbox (optional)

For a disposable local kind cluster only:

```bash
kind create cluster --name metaguard
docker build -t metaguard-ai:local .
kind load docker-image metaguard-ai:local --name metaguard
kubectl --context kind-metaguard apply -f deploy/k8s/lab.yaml
kubectl --context kind-metaguard port-forward svc/metaguard-lab 8000:8000
# Cleanup: kind delete cluster --name metaguard
```

Deploys the simulator, not separate service workloads. No Kubernetes API recovery controller or service account token. One replica because state is in memory.

## Tests and API

```bash
python -m pytest -q
node --check metaguard/static/app.js
curl http://127.0.0.1:8000/api/state
curl -X POST http://127.0.0.1:8000/api/faults -H 'Content-Type: application/json' -d '{"target":"gateway","fault":"outage"}'
curl http://127.0.0.1:8000/api/diagnosis
curl -X POST http://127.0.0.1:8000/api/recovery -H 'Content-Type: application/json' -d '{"target":"gateway","action":"failover","confirmed":true}'
```

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/state` | Services, incidents, history, diagnosis |
| GET | `/api/config` | Targets and scenarios |
| GET | `/api/diagnosis` | Ranked hypotheses and evidence |
| POST | `/api/faults` | Inject synthetic fault |
| POST | `/api/recovery` | Approve simulated recovery |
| GET | `/metrics` | Prometheus exposition |
| GET | `/healthz` | Lab process health |
| GET | `/demo/{service}` | Modeled HTTP response |

## Repository structure

```text
metaguard/          FastAPI, simulator, AI/tracing extras, default web UI
frontend/           Optional React dashboard
 tests/             Unit, API and optional graph tests
 deploy/            Prometheus, Grafana and Kubernetes configuration
 docs/              Design notes, demo script, verification report
 .github/workflows/ CI
 Dockerfile         Non-root lab image
 compose.yaml       Local observability stack
```

## Publish to GitHub

Create an empty repository named `metaguard-ai`. In the extracted project folder:

```bash
git init
git add .
git commit -m "Build independent AI reliability engineering lab"
git branch -M main
git remote add origin https://github.com/YOUR_USERNAME/metaguard-ai.git
git push -u origin main
```

Replace `YOUR_USERNAME`. Review, run and measure the project before making portfolio claims. See [demo](docs/DEMO.md), [design](docs/DESIGN.md), and [verification](docs/VERIFICATION.md).

## Responsible use and limitations

Local educational demo only. Mutation endpoints deliberately have no authentication: do not expose the lab publicly. A real service needs authentication, authorization, durable shared state, audit retention, validated runbooks, rate limits, deployment integrations and independent load/fault tests. The recovery API uses an explicit boolean confirmation and an allowlisted target/action; a simulation-only fault oracle checks compatibility. No claims about actual Meta outages, production recovery or measured production improvements are made. MIT license; dependencies retain their licenses.