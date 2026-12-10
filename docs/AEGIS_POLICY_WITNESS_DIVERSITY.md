# AEGIS policy witness implementation diversity

## Outcome

This increment removes a common-mode verification weakness in the independent
policy witness. The signed policy and two isolated witness keys from TP-EXP-0083
were previously evaluated by one Python policy implementation. A second,
independently written Go standard-library evaluator now parses the same public
bundle, verifies the policy-root and both witness Ed25519 signatures, applies the
same fail-closed semantics, and emits a separate receipt. A TruePanel consensus
adapter requires exact agreement on subject, evidence, policy, witness identities,
threshold, negative coverage, authority denials, and unsafe acceptances.

This proves implementation diversity, not independent operation. Both evaluators
still run in one CI trust domain. Separately governed runners, operator-held keys,
hardware-backed custody, root rotation, revocation, and real staging evidence
remain explicit coverage gaps.

## Recovery Coverage Matrix

| Fault | Detection and evidence | Probable cause | Safest action | Machine verification | HoloDeck coverage |
|---|---|---|---|---|---|
| Python policy evaluator holds | Python receipt status and errors | Signed policy or predecessor failed the existing evaluator | Quarantine the bundle and preserve both receipts | Consensus remains HOLD | `python-policy-held` |
| Go evaluator holds | Go receipt status and exact error set | Independent implementation rejected policy, signature, or evidence | Do not prefer the available result; inspect the disagreement | Both implementations must rehearse | `go-policy-held` |
| Duplicate implementation identity | Go oracle identity | Two labels may conceal one implementation | Restore the distinct Go runner; do not count it twice | Exact oracle identities required | `duplicate-implementation-identity` |
| Subject disagreement | Raw subject SHA-256 in both receipts | Substitution, stale input, or path mix-up | Rebuild from the exact same-run subject | Both digests equal raw subject | `subject-consensus-failure` |
| Evidence disagreement | Canonical external receipt digest | Different predecessor view | Preserve receipts and replay the exact artifact | Evidence digests must match | `evidence-consensus-failure` |
| Policy disagreement | Canonical signed policy digest | Parser/canonicalization or policy substitution | Quarantine policy and signatures | Policy digests must match | `policy-consensus-failure` |
| Missing negative coverage | Go mutation count and named held faults | Evaluator shipped without fail-closed regression coverage | Restore all required mutations before trust | At least seven negative paths | `negative-coverage-missing` |
| Unsafe acceptance | Per-oracle unsafe count | Policy bug accepted an adversarial path | Stop review and preserve the counterexample | Exactly zero accepted faults | `unsafe-acceptance` |
| Authority escalation | Signed/derived authority fields | Verification attempted to grant operations | Reject and require all authority fields false | Consensus adapter checks both receipts | `authority-escalation` |
| Verification network access | Go receipt network count and source import boundary | Offline verifier became service-dependent | Remove network dependency and rerun | Exactly zero calls; no `net/http` import | `verification-network-call` |
| Incomplete signature coverage | Go signature-verification count | Policy root or one witness was not authenticated | Reverify all three signatures | Exactly three verifications | `signature-coverage-missing` |
| Healthy implementation-diverse consensus | Exact paired receipts | Both evaluators independently satisfy the same contract | Preserve both receipts; do not promote production trust | All exact predicates pass | `python-go-policy-consensus` |

The universal matrix advances to **134 / 134 covered**. Twelve deterministic
scenarios produce one rehearsal and eleven expected holds. Seven related signals
correlate to at most one evidence-backed incident, reducing seven independent
alerts by **86%**. The inherited cooling scenario still identifies the shared
cause at sample 19 versus isolated thresholds at sample 46, a 27-sample lead.

## Architecture and CI contract

- `go-policy-witness-oracle` uses only Go's `crypto/ed25519`, `crypto/x509`,
  `encoding/json`, `encoding/pem`, `crypto/sha256`, and other standard packages.
- It has no module requirements, network client, credential path, runtime service,
  or TruePanel appliance dependency.
- The evaluator independently reconstructs canonical JSON and verifies the policy
  root plus both decision signatures.
- Seven embedded mutations must hold before the Go receipt can be emitted.
- The Python consensus adapter rejects any digest, identity, coverage, safety, or
  authority disagreement.
- The terminal CI job consumes same-run TP-EXP-0083 artifacts, staging subject,
  and external-conformance receipt, then preserves the Go receipt, consensus
  receipt, and deterministic HoloDeck checkride.

## Prior-Art Field Report

Research and source inspection were refreshed on 2026-12-09.

| Candidate | Actual material inspected | What it supplies or teaches | Maturity / fit / weight | License and obligations | Recommendation |
|---|---|---|---|---|---|
| [Witness v0.12.0](https://github.com/in-toto/witness/releases/tag/v0.12.0) and [policy concepts](https://github.com/in-toto/witness/blob/main/docs/concepts/policy.md) | Security release, signed DSSE policy format, expiry, steps, attestors, collections, policy docs | Closest end-to-end precedent for signed evidence policy; coordinated hardening shows why zero-step, empty requirement, duplicate attestor, timestamp, and signature failures must hold | Active, tested, exact semantics; full binary/control-plane behavior is more than this offline appliance boundary needs | Apache-2.0; no source or binary copied | **Adapt fail-closed semantics; keep the replaceable interface.** |
| [Cedar 4.15](https://docs.rs/cedar-policy/latest/cedar_policy/) and [cedar-spec](https://github.com/cedar-policy/cedar-spec) | Rust authorizer API, Lean interface, formal model, DRT README and fuzz targets | Strongest adjacent lesson: compare a production implementation with a separately expressed formal semantics through differential randomized testing | CNCF Sandbox, active, formally verified; Rust graph and authorization model are disproportionate for one fixed recovery policy | Apache-2.0; adoption would require dependency and notice tracking | **Adapt differential-consensus discipline; do not embed tonight.** |
| [OPA v1.23.1](https://github.com/open-policy-agent/opa/releases/tag/v1.23.1) | Release/security notes, `v1/bundle/keys.go`, bundle tests, signed-bundle configuration docs | Mature general policy engine and strong test corpus; recent fixes demonstrate that optional signatures, delta bundles, and signature filename handling are security-sensitive | Active and capable, but roughly 62 MB plus Rego/bundle/service behavior; configuration can intentionally make signatures optional | Apache-2.0; binary/library adoption requires notice and security-update ownership | **Reject integration for this fixed offline contract; keep watching signed-bundle hardening.** |
| [TUF specification](https://theupdateframework.github.io/specification/latest/) | Root update workflow, unique-key threshold counting, rollback/freeze rules, key migration | Exact precedent for requiring unique implementations/keys and refusing availability-driven threshold downgrades | CNCF Graduated specification and multiple implementations; full update framework is unrelated weight here | Specification guidance; implementations are permissively licensed | **Retain threshold and rollback semantics as architecture.** |
| [CUE v0.18](https://cue.dev/docs/releases/notes/) | Release notes, repository README, validation and closed-struct behavior | Excellent schema/configuration validation and closed-world constraints | Active and Apache-2.0, but adds a Go 1.26 toolchain and a broad evaluator for a small exact schema | Apache-2.0; dependency/notice obligations if incorporated | **Revisit when policies become user-authored; do not add now.** |
| [Sigstore policy-controller](https://github.com/sigstore/policy-controller) | Admission architecture, policy evaluation and Kubernetes integration docs | Demonstrates policy plus artifact verification at an enforcement boundary | Mature for Kubernetes admission; wrong platform and grants a control-plane role AEGIS explicitly denies | Apache-2.0 | **Architectural reference only.** |
| [SPIFFE trust bundles](https://spiffe.io/docs/latest/spiffe-specs/spiffe_trust_domain_and_bundle/) | Bundle sequence, trust-domain separation, key addition/removal, refresh semantics | Useful future model for keeping separately operated witness roots distinct during rotation | Mature identity standard; live bundle distribution is premature | Apache-2.0 ecosystem specifications and implementations vary | **Use later for runner trust-domain commissioning.** |

### Build versus adopt

The smallest legitimate shortcut is Cedar's differential-testing architecture, not
its authorization runtime. TruePanel adapted the idea by writing the second policy
evaluator in another language and standard library, preserving exact paired
receipts and a mutation corpus. No Cedar, Witness, OPA, CUE, Sigstore, or SPIFFE
code, schema, binary, service, or dependency was incorporated. The Go oracle is
original TruePanel code and imports only the Go standard library, so this increment
adds no third-party notice.

### Rejected and failed paths

- Labeling two signatures produced by one evaluator as implementation diversity
  was rejected; it only proves key separation.
- Embedding Witness was rejected because it would still run inside the same CI
  custody boundary and add unrelated attestors, tracing, and services.
- OPA was rejected because its signed-bundle modes and recent security hardening
  create a larger configuration and update surface than the fixed policy needs.
- Cedar and CUE were rejected as runtime dependencies because their strongest
  lessons can be adopted without importing their evaluators.
- Kubernetes admission was rejected because AEGIS is evidence-only and grants no
  deployment or mutation authority.
- A second wrapper around the Python evaluator was rejected because it would not
  create implementation diversity.
- The local environment exposes a non-Go `/usr/bin/go`; compilation is therefore
  delegated to the pinned hosted Go toolchain, while Python tests statically enforce
  the zero-dependency and zero-network source boundary.

### Collaboration opportunity

The Cedar specification/DRT maintainers are the most promising collaboration for
reviewing AEGIS's differential policy corpus and advising how to grow it from fixed
mutations toward generated cross-implementation cases. Witness/go-witness
maintainers remain the best fit for mapping the compact receipt into their signed
policy ecosystem. JT could approach both projects with the offline NAS fixture and
ask whether it is useful as a small cross-language conformance corpus. No maintainer
was contacted and nothing was posted externally.

## Safety and remaining risk

This is simulation and CI evidence only. It performs no live host read, network
verification, deployment, runtime mutation, storage operation, or hardware action.
No private key is preserved. Production trust remains false.

The strongest remaining risk is custody rather than code: both implementations run
inside one CI provider and consume locally generated keys. The next step is to run
the exact public bundle on two separately operated offline runners with
hardware-backed keys, governed policy-root rotation/revocation, and independently
captured staging evidence.
