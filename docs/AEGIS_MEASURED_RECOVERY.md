# AEGIS measured recovery replay

This draft follows #312 (and transitively the frozen #78). Accepted `main`
was inspected at `74237bf`; the new branch is stacked on #312 so the review
diff contains only the measured follow-up.

## What is actually measured

The previous lab envelope checks agreement between supplied claims. That is a
useful format regression, not detector execution or independent provenance.
The compatibility appraiser now holds field eligibility even when a caller
sets every purported approval flag. No field input is processed in this change.

The new HoloDeck replay sends a bounded sequence of synthetic telemetry
through a fresh ORACLE engine and the existing AEGIS correlation policy. The
same stream goes to a separate isolated-threshold comparator. The first
diagnosis and first threshold entries are captured in Black Box, as is the
terminal verification snapshot. Pathfinder's existing fan and thermal
verifiers plus explicit delivery, two-temperature and unrelated-signal
checks must agree for three consecutive terminal samples. Restored telemetry
is injected by the fixture, never by a control action. The SMART and network
values are synthetic guards, not independent Lifeline member adjudication.

| Fixture | Observation |
|---|---|
| Fan delivery degrades; drive and later CPU heat rise; synthetic recovery follows | Shared cause at index 19, first isolated trip at 46 (27 sample lead). 0.83 rule score, not a calibrated probability. One probable cause versus two distinct threshold codes over the run. |
| Fan recovers, drive remains warm | HOLD; fan speed alone is not recovery. |
| Two healthy samples, then heat returns | HOLD; terminal streak resets. |
| Temperatures normalize while SMART worsens | HOLD; unrelated storage guard holds the result. |
| Ambient drift / workload heat with healthy delivery | Neither produces a shared-cooling diagnosis. |

The **catalog Recovery Coverage Matrix is 8/8 rehearsed paths**, with new
executed positive/negative cases linked to the fan-stall and thermal rows.
These catalog rows are not the previous draft's cumulative checkride counters.
The UI presents the replay's actual diagnosis, rule score, signals, lead,
verification and field gap beside (not in place of) the live incident. CI
rebuilds and archives the exact evidence on an independent Linux job, without
changing the existing cross-runner provenance gate or its required attempts.

## Prior-Art Field Report

| Candidate | Inspected behavior and fit | Decision and license |
|---|---|---|
| [Prometheus promtool](https://github.com/prometheus/prometheus/blob/main/cmd/promtool/unittest.go) and [Alertmanager](https://github.com/prometheus/alertmanager/blob/main/inhibit/inhibit.go) | Rule unit tests execute against input series; inhibition uses alert labels and rules, not a causal diagnosis. Mature tested ecosystem, but loading its Go engine and data model would duplicate TruePanel's detector. | Adapt the executable input/expected-result pattern. Do not adopt the runtime or mute independent faults. Apache-2.0. |
| [Scrutiny](https://github.com/scrutiny-org/scrutiny/blob/master/example.collector.yaml) and [TrueNAS API client](https://github.com/truenas/api_client) | Scrutiny has per-device smartctl overrides and historic SMART/UI context; device access and vendor-specific attribution matter. TrueNAS's official client describes version-sensitive JSON-RPC/legacy APIs. Neither supplies a safe QNAP cooling replay. | Use Scrutiny as a future offline fixture vocabulary reference (MIT). Consider a pinned TrueNAS adapter separately; no client licensing decision made here and no credentialed collector installed. |
| [FoundationDB simulation](https://apple.github.io/foundationdb/testing.html) and [Shopify Toxiproxy](https://github.com/shopify/toxiproxy/blob/main/toxics/latency.go) | Exercise production logic in simulated time. Toxiproxy's latency pipe is configurable but uses real transport and optional jitter; its mature TCP scope does not model thermal recovery. | Borrow the same-engine testing principle; reject both runtimes for this narrow task. Toxiproxy MIT; FoundationDB simulation is an architectural reference only. |
| [Salesforce PyRCA](https://github.com/salesforce/PyRCA/blob/main/pyrca/analyzers/random_walk.py) | Causal graph random-walk ranking could challenge rule score ordering on a labeled cohort. Scientific dependencies and the pickle-load path in the inspected analyzer make it a poor embedded or untrusted-input choice. | Revisit as an isolated comparator on reviewed data; BSD-3-Clause. |
| [StackStorm Orquesta](https://github.com/StackStorm/orquesta) | Separates workflow state evaluation from execution. Less aligned once a service needs orchestration persistence, action runners, and messaging. | Keep the evaluation/execution boundary; reject action orchestration for this increment. Apache-2.0. |

The strongest collaboration lead is Scrutiny: JT could compare redacted
ATA/NVMe/SAT telemetry fixture shapes and missing-value behavior without
sharing device identifiers or adopting a second live collector. No contact
was made. No third-party code, dependencies, schemas or datasets were added;
the shortcut was adapting the fixture-driven test pattern around existing
TruePanel engines. No new license notices are required for this increment.

## Risks and next step

One modeled positive cooling trajectory is not field accuracy. The replay
assumes one chassis cooling domain and regularly spaced, complete samples.
The legacy receipt appraisal is not source authentication. CI's prior macOS
queue cancellation and mixed-attempt rejection were not worked around by
weakening the attestation gate. Next: add a bounded, opted-in sanitized
capture with explicit source identity, event times and independent review;
require this evidence before enabling any field promotion. Never infer a
recovery from a single healthy sample or from data disappearance.

**NO DEPLOY.** No live connection, hardware actuation, storage/network change,
boot task edit, service change, production promotion, or main merge.
