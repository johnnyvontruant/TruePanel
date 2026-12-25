# AEGIS cooling evidence gaps

This offline lab follow-up depends directly on PR #313 and transitively on
the frozen PR #78. The accepted main ancestor checked before branching was
`74237bf`. The real machine and the existing release gates are untouched.

## What changed

The v1 measured replay still reproduces byte for byte. The new timed
interface accepts only bounded, strictly increasing integer fixture ticks
and a known set of synthetic metrics. An absent signal, explicit null, or a
skipped tick opens a Black Box gap record, resets ORACLE's observation
window, and discards the verification streak. An already observed diagnosis
remains available as history; no cause is inferred across a pre-diagnosis
gap. Present SMART/link values are evaluated even in a partial row, so an
observed regression cannot disappear with another missing signal. Unseen
values are never inferred from the last good sample.

Recovery needs a fresh run of three complete, consecutive terminal
observations and matching Pathfinder checks. In this lab, “stable” means
no difference was observed among available guard readings; it does not
prove what happened during the gap. A synthetic pass remains ineligible for
field trust or control. Mission Control shows the historical hold and fresh
window count, separately from the live incident.

| Scenario | Observed result |
|---|---|
| Continuous control | Correlated diagnosis at tick 19 versus first isolated threshold at 46; 27 ticks earlier with one probable cause versus two threshold codes. |
| Missing drive temperature, missing SMART, or silent tick | HOLD with one of three required complete terminal observations. |
| Three complete fresh observations after a gap | LAB_VERIFIED; the gap remains in Black Box. |
| Fan RPM disappears before diagnosis | INDETERMINATE, not a healthy result and not a diagnosed cooling fault. |

The catalog stays 8/8 rehearsed; six new timed cases add linked lab
coverage to fan, thermal, and the SMART guard (not a new disk-remediation
claim). Linux CI replays both generations and archives their exact inputs,
verdicts and audit frames. A replay with a nonmonotonic or duplicate clock
is rejected rather than sorted to look healthy. A real collector may have
jitter, duplicate timestamps or per-signal age metadata; none is normalized
or labeled field-safe by this fixture API.

## Prior-Art Field Report

| Candidate | What transfers and what does not | Decision / license |
|---|---|---|
| [promtool series tests](https://prometheus.io/docs/prometheus/latest/configuration/unit_testing_rules/) and [runner code](https://github.com/prometheus/prometheus/blob/main/cmd/promtool/unittest.go) | Distinguishes missing scrapes and stale markers. Label-preserving executable fixtures save building a second detector; embedding the Go rule engine does not help Pathfinder. | Adapt the input-fixture concept; no code/runtime copied. Apache-2.0. |
| [OpenTelemetry metric flags](https://github.com/open-telemetry/opentelemetry-proto/blob/main/opentelemetry/proto/metrics/v1/metrics.proto) | Explicit no-recorded-value bit, separate from the numeric value. Useful future adapter boundary; collector, protobuf transport, and source registration add dependencies. | Adapt semantics only; no OTLP ingest or schema copied. Apache-2.0. |
| [smartctl_exporter implementation](https://github.com/prometheus-community/smartctl_exporter/blob/master/smartctl.go) and [Scrutiny collector config](https://github.com/scrutiny-org/scrutiny/blob/master/example.collector.yaml) | Existing SMART readers handle device quirks at the collection boundary. Useful redacted ATA/SAT/NVMe fixtures; installing another device-access process would expand privileges with no fixture benefit. | Candidate offline fixture vocabulary, not an embedded or live collector. Apache-2.0 / MIT respectively. |
| [TrueNAS API client](https://github.com/truenas/api_client) and [QNAP SNMP exporter](https://github.com/sebbegg/qnap-snmp-exporter) | Adapter leads for version and device-specific metric availability. Neither is necessary for a timestamped synthetic proof. | Defer live integrations and license clearance; no credentialed collection, source reuse, or network config. |
| [Litmus probes](https://litmuschaos.github.io/litmus/experiments/concepts/chaos-resources/probes/litmus-probes/) and [Toxiproxy latency code](https://github.com/Shopify/toxiproxy/blob/main/toxics/latency.go) | Probes keep result criteria explicit; Toxiproxy introduces separately testable transport faults, but uses real TCP and optional jitter. | Adopt neither runtime; use native deterministic fault inputs. Litmus Apache-2.0, Toxiproxy MIT. |

The best collaboration lead for JT is the Prometheus smartctl_exporter
community: compare redacted cases where SMART data arrives but a
temperature attribute is unavailable. No contact was made. The included
shortcut is TruePanel-owned gap semantics and fixture-backed verification;
no third-party code, schema, binary, data, or dependency was incorporated.

**NO DEPLOY.** Next: obtain an opted-in, redacted passive recording with
per-signal timestamps and verified provenance, then calibrate acceptable
cadence and freshness explicitly rather than transplanting synthetic ticks.
