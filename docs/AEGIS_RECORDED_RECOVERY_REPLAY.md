# AEGIS Recorded Recovery Replay

## Outcome

This increment adds the governed boundary between deterministic HoloDeck
rehearsal and evidence from a recorded recovery. AEGIS can reproduce an exact,
content-bound Black Box recording offline, but a synthetic recording remains
lab-only evidence. It cannot become field-valid merely because replay succeeds.

The interface is read-only. It performs no collection, host access, repair,
network request, hardware action, deployment, or production-trust promotion.

## Architecture

The TruePanel-owned `recorded_recovery_replay` interface:

1. verifies the recording schema and canonical SHA-256 integrity;
2. requires privacy sanitization and absence of credentials and host identifiers;
3. checks monotonic event time and sample ordering;
4. requires at least two minutes before the incident and after recovery;
5. requires an observed recovery event rather than an inferred endpoint;
6. binds the replay to the exact recovery rehearsal receipt and recording;
7. compares incident, probable cause, detection timing, and four recovery criteria;
8. denies network, hardware, mutation, control, and production authority; and
9. keeps source consent and independent operator review as separate field gates.

`RECORDED_RECOVERY_LAB_REPRODUCED` therefore means only that the deterministic
offline replay agrees with its reviewed synthetic input. Field eligibility still
requires an explicitly opted-in field recording and independent approval.

## HoloDeck proof

The synthetic shared-cooling recording preserves the original evidence chain:
fan-delivery degradation, PWM saturation, system-temperature rise, and
drive-temperature drift correlate at sample 19. An isolated threshold first
fires at sample 46, retaining the 27-sample lead. Twenty-five related signals
produce at most one incident, a 96% reduction from independent alerts.

Ten deterministic cases cover one lab reproduction and nine HOLD paths:

- recording integrity drift;
- unsanitized recording;
- insufficient pre-incident context;
- missing observed recovery;
- rehearsal-receipt substitution;
- recorded-cause disagreement;
- detection-timing disagreement;
- a replay network action; and
- production-trust escalation.

The Recovery Coverage Matrix advances from 265/265 to 275/275. Field-eligible
recordings remain zero, deliberately.

## CI contract

CI regenerates the replay appraisal byte-for-byte and includes it in the
cross-runner evidence artifact. Tests require every scenario to remain
field-ineligible and require any input, timing, privacy, receipt, outcome, or
authority mismatch to hold. An actionable recovery cannot acquire field status
from a synthetic fixture or successful simulation.

## Prior-Art Field Report

Research was refreshed on 2026-12-22. Source, architecture, tests, decision
records, result reports, and licenses were inspected rather than relying only on
repository descriptions.

| Candidate | What it teaches or supplies | Maturity / platform fit | License | Decision |
|---|---|---|---|---|
| [Rewind](https://github.com/paultanay/rewind) | A bounded portable incident bundle, per-source `ok`/`partial`/`failed`/`skipped` status, canonical identities, deterministic ordering, and an offline replay boundary that does not contact live systems. | Young but unusually close to AEGIS. Go collectors and observability APIs are unnecessary for the current fixture-only boundary. | Apache-2.0 | Adapt the bounded bundle, explicit partial-source status, and offline-only trust rules as ideas. Do not import code. |
| [OpenFleet Replay](https://github.com/saiken13/openfleet-replay) | Re-run detection rules over old telemetry, gate CI on regressions, aggregate at the edge, and preserve architectural decisions instead of raw high-volume sensor payloads. | Broad and well-tested, but its ROS 2, PostgreSQL, Redis, React, C/C++, and emulator stack is too heavy for TruePanel. | Apache-2.0 | Architectural reference for future hardware telemetry adapters; reject runtime adoption. |
| [Faultline](https://github.com/AnushSonone/faultline) | Synchronized event-time replay and decomposable evidence scores. Its published real-data result is the essential warning: 100% synthetic top-1 became 26.7% on RCAEval real cases. | Strong experimental discipline and honest measurements; Rust/React/RCAEval stack is unnecessary here. | MIT | Adapt claim discipline and synthetic-versus-real separation. Do not reuse scoring code until TruePanel has representative recordings. |
| [SpanReplay](https://github.com/Victoria824/SpanReplay) | Privacy-aware replay records, raw-content retention disabled by default, deterministic drift checks, and machine-readable external-observability evidence. | Good CI and privacy concepts, but designed for distributed AI services with OpenTelemetry, Tempo, Loki, Grafana, Kubernetes, and optional Datadog. | Apache-2.0 | Adapt privacy-default and evidence-binding ideas only. Reject the service stack. |
| [TraceDrill](https://github.com/Anurup-R-Krishnan/TraceDrill) | Separates local deterministic certification from live observability certification and refuses to treat a local SQLite record as external proof. | Useful boundary model; agent/SigNoz focus and young project limit direct reuse. | License must be rechecked before reuse. | Inspiration only; no source or schema copied. |
| [OpenSRE](https://www.opensre.com/) | Structured alert intake, bounded context gathering, testable hypotheses, and evidence-backed recommendations. | More autonomous and LLM-heavy than this deterministic gate. | Apache-2.0 | Candidate future explanation adapter, never the deterministic trust oracle. |

### Build versus adopt

Build this narrow gate in TruePanel. It is dependency-free and must bind native
AEGIS incident, guidance, receipt, HoloDeck, and Black Box semantics. Importing a
robotics or distributed-observability platform would add databases, services,
collectors, privileged components, and a much larger attack surface.

No third-party code, schema, binary, dependency, credential, or private material
was copied or added. All implementation and fixtures are original TruePanel
work. No new notice is required.

### Rejected candidates and failed approaches

- Successful synthetic replay as field validation was rejected because clean
  synthetic accuracy can materially overstate real-world performance.
- A recording digest without ordered event time was rejected because it cannot
  prove what preceded detection or recovery.
- A final healthy sample without an observed recovery event was rejected because
  disappearance and recovery are not equivalent.
- Raw recordings were rejected; credentials and host identifiers must be absent.
- Rewind, OpenFleet Replay, SpanReplay, and OpenSRE runtime adoption was rejected
  for dependency and service weight beyond this bounded problem.
- Faultline scoring was rejected for now because TruePanel lacks a representative
  field corpus on which to justify weights or accuracy claims.

### Collaboration opportunity

Rewind is the most promising project for JT to approach. Its maintainer is
working on almost the same portable, deterministic, offline incident bundle
boundary, with disciplined partial-source and provenance semantics. OpenFleet
Replay is the best second conversation for transferable hardware replay and
regression-gating experience.

## Remaining risks and strongest next step

The proof uses one synthetic recording, so it says nothing about field accuracy,
sensor bias, recording completeness, operator independence, or actual recovery
effectiveness. SHA-256 supplies content integrity, not source authentication or
independent time. The 94% cause confidence remains a fixture claim.

The strongest next step is unchanged but now has a safe intake contract: obtain
one explicitly opted-in, privacy-sanitized Black Box recording of a resolved
cooling incident, preserve the original outside this repository, ingest only the
bounded derivative, and require independent operator review before setting any
field-eligible bit.

## Safety status

**NO DEPLOY.** No BattleStation access, host or service change, boot-task edit,
hardware actuation, storage or network operation, credential handling, trust
promotion, or main-branch merge occurred.
