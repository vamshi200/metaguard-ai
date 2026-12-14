# MetaGuard AI

**AI-assisted outage detection, incident diagnosis and controlled recovery for distributed systems**

![Python](https://img.shields.io/badge/Python-3.12%2B-3776AB)
![FastAPI](https://img.shields.io/badge/FastAPI-Backend-009688)
![scikit-learn](https://img.shields.io/badge/ML-Isolation%20Forest-F7931E)
![License](https://img.shields.io/badge/License-MIT-blue)
![Environment](https://img.shields.io/badge/Environment-Simulation-orange)

MetaGuard AI is an independent reliability engineering lab that explores how large-scale applications can detect abnormal service behavior, identify likely shared-dependency failures, recommend a recovery action and verify that services have returned to a healthy state. It combines machine learning, dependency-aware incident analysis, observability and human-approved remediation in a reproducible sandbox.

## Real-world motivation: December 13–14, 2026 Meta outage

On the evening of December 13 in the United States (December 14 UTC), users reported disruptions to Instagram, WhatsApp, Facebook and other Meta services. Reuters reported that Downdetector had received more than 32,900 Instagram problem reports by the first timestamp below. The incident illustrates why failures that affect multiple applications deserve rapid detection, correlation and carefully controlled recovery.

| Incident reference | Timestamp |
|---|---|
| Documented outage-report snapshot | December 13, 2026, 10:36 PM CST (US Central) |
| Same moment in Eastern time | December 13, 2026, 11:36 PM EST |
| Same moment in UTC | December 14, 2026, 04:36 UTC |
| ISO 8601 reference timestamp | `2026-12-14T04:36:00Z` |
| Later report snapshot | December 14, 2026, 05:32 UTC (more than 25,800 Instagram problem reports) |

Source: [Reuters — Instagram, WhatsApp and other Meta products experience disruptions, December 14, 2026](https://www.reuters.com/technology/metas-instagram-facebook-whatsapp-down-thousands-us-users-downdetector-shows-2026-12-14/).

**Important distinction:** These are published observations of user reports, not the confirmed outage start time, total affected population or restoration time. The technical root cause was not established in the cited report. The gateway and database failure scenarios in this repository are hypothetical engineering exercises, not findings about Meta's incident.

## The engineering problem

When multiple applications become degraded at once, independent alerts can overwhelm an on-call engineer. Symptoms such as elevated error rates and latency can appear in several downstream services even when one shared dependency is responsible. A useful incident-response system must separate symptoms from plausible causes, present evidence, restrict recovery actions and verify recovery rather than assume an action succeeded.

### How MetaGuard AI addresses it

| Stage | What the lab does | Why it matters |
|---|---|---|
| Observe | Collects synthetic error fractions, modeled p95 latency, saturation and structured events | Establishes signals for incident analysis |
| Detect | Applies a seeded Isolation Forest model and a material-deviation threshold | Flags substantial deviations from the healthy baseline |
| Diagnose | Ranks anomalous components using telemetry and dependency topology | Prioritizes likely shared causes over downstream symptoms |
| Mitigate | Recommends an allowlisted simulated failover, rollback or scaling action | Keeps response explicit and bounded |
| Approve | Requires an operator to confirm the suggested action | Prevents autonomous or accidental remediation |
| Verify | Requires three healthy samples before closing an incident | Separates attempted recovery from verified recovery |

### Failure scenarios

| Scenario | Example target | Simulated response |
|---|---|---|
| Dependency outage | API gateway | Failover |
| Elevated latency | Database | Failover |
| Faulty deployment | Feed service | Rollback |
| Resource saturation | Chat service | Scale |

For example, injecting a gateway outage propagates modeled failures to the feed, chat and social components. The diagnosis engine ranks the shared gateway above affected applications, presents supporting metrics, and recommends a simulated failover. After operator approval, the verification loop confirms three healthy observations and records elapsed recovery time.

This is an independent educational project, not affiliated with Meta, Instagram or WhatsApp. It does not connect to their production systems, reproduce the actual outage or claim to have resolved it. All service models, faults and telemetry are synthetic.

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

## Clone and explore the repository

```bash
git clone https://github.com/vamshi200/metaguard-ai.git
cd metaguard-ai
```

Follow the quick-start instructions above. Review the [demo walkthrough](docs/DEMO.md), [design and tradeoffs](docs/DESIGN.md), and [verification report](docs/VERIFICATION.md) for implementation details and test coverage.

## Validation and future direction

The original creation-environment verification reported eight passing backend tests and one skipped optional graph test. See the verification report for the precise scope. GitHub Actions and deployment integrations should be independently verified before making further claims. The next engineering milestone is to replace modeled components with instrumented, independently deployed services, add durable incident storage and authenticated approval workflows, and evaluate detection accuracy and recovery time on unseen faults.

## Responsible use and limitations

Local educational demo only. Mutation endpoints deliberately have no authentication: do not expose the lab publicly. A real service needs authentication, authorization, durable shared state, audit retention, validated runbooks, rate limits, deployment integrations and independent load/fault tests. The recovery API uses an explicit boolean confirmation and an allowlisted target/action; a simulation-only fault oracle checks compatibility. No claims about actual Meta outages, production recovery or measured production improvements are made. MIT license; dependencies retain their licenses.