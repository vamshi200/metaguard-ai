# Design and tradeoffs

## State and concurrency
A single Lab owns a seeded generator, active fault map, samples, bounded metric/event history and incident records. An RLock serializes snapshots and mutations; a lifespan task samples on a worker thread. No shared durable store or multi-replica support. An incident groups all simultaneously unhealthy components, not a distributed incident correlation engine.

## Signals and detection
Each sample models 100 requests. Error fraction is errors / 100; p95 and utilization are generated, not measured percentiles or resource usage. A gateway/database fault propagates through a static dependency graph. Isolation Forest trains on seeded healthy data, then a material deviation gate suppresses benign outliers. Reproducibility is not evidence of generalization to production telemetry.

## Diagnosis
Ranking combines twice the number of downstream affected components, error fraction, bounded latency and utilization. A shared root is favored over symptomatic leaves. Heuristics label overload, outage, bad deployment or latency based on metric bands. Real mechanisms can share signals; validate with deploy events, traces and independent probes. Multiple faults may mask leaf issues until a dependency recovers.

## Recovery
Open → verifying → resolved. New anomalies during verification return the incident to open. Three healthy samples are mandatory. Approval is explicit; compatibility is checked against simulation state. Actions are internal mutations, no shell calls, external targets, credentials or infrastructure write permissions. Recovery duration starts at detection and ends at the third healthy sample, not at action click. Model narration has no recovery authority.

## Future work
Instrument independent services; add telemetry replay and labeled fault datasets; implement persistent incidents, authenticated approvals and append-only audits; evaluate unseen failures; add a restricted controller in a separate namespace with dry-run, cooldown, rollback and post-action checks. These are proposals, not implemented capabilities.
