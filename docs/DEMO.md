# Portfolio demo

## 90-second video
- 0–15s: Introduce the independent lab and healthy dashboard.
- 15–35s: Inject gateway outage; show four affected components and SEV-1.
- 35–55s: Explain why topology favors the shared dependency and where Isolation Forest contributes.
- 55–75s: Approve simulated failover, show three healthy samples and observed duration.
- 75–90s: Explain safety boundaries, tests and next steps for real telemetry.

## GitHub description
Independent AI-assisted reliability engineering lab with synthetic incident injection, anomaly detection, dependency-aware root-cause hypotheses, approval-gated simulated recovery, and Prometheus/Grafana observability.

## Suggested LinkedIn post (after reviewing and running the project)
I built an independent reliability engineering lab to explore how distributed platforms detect and recover from service failures. MetaGuard AI models five interconnected components and simulates shared-dependency outages, bad deployments, latency and overload. The lab combines Isolation Forest with topology-aware diagnosis, operator-approved recovery and health verification. I also included Prometheus/Grafana configuration and an optional read-only LangGraph incident summary. All faults and telemetry are synthetic; this project is not connected to Meta's production systems. My next step is evaluating the approach against real instrumented microservices and unseen failures.

Add your own URL, demo video and measured results; don't claim affiliation or production impact.

## Interview preparation
- Why combine anomaly detection and topology instead of relying on an LLM?
- How do you distinguish downstream symptoms from root dependency failure?
- What safeguards are needed for a production recovery controller?
- How do you evaluate false positives, ranking and recovery time on unseen incidents?
