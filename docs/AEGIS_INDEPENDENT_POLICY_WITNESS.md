# AEGIS Independent Policy Witness

## Outcome

This increment places a signed, versioned policy between three-oracle DSSE
conformance and any later trust decision. One policy-root signature and two
distinct Ed25519 witness decisions must bind the exact staging subject, exact
external-conformance receipt, policy digest, decision epoch, and every authority
denial. The keys are generated in isolated HoloDeck paths and private material is
deleted before evidence preservation.

The successful state is **INDEPENDENT POLICY WITNESS REHEARSED**. It is not a
claim that the witnesses are separately operated, hardware-backed, or production
governed. The Recovery Coverage Matrix reaches **122/122** with zero simulated
gaps. Twelve scenarios produce one PASS and eleven fail-closed HOLD outcomes;
six related signals become at most one incident (**83% alert reduction**). The
fan-degradation proof remains bound at sample 19 versus isolated threshold sample
46 (**27-sample lead**).

## Architecture

- **HoloDeck** creates separate policy-root, witness-alpha, and witness-bravo
  Ed25519 keys, signs the exact policy and decisions, verifies the complete
  bundle, deletes all private keys, and preserves only public evidence.
- **ORACLE** requires the exact Python/OpenSSL, Go standard-library, and pinned
  go-securesystemslib receipt set from the predecessor.
- **Black Box** records one sanitized frame for every pass or hold outcome and
  never retains raw signatures or private keys.
- **Lifeline** presents only the safest recovery: quarantine the policy and both
  decisions, replace the affected custodian evidence, and never reduce quorum.
- **Pathfinder** maps policy signature, expiry, step, attestor, subject, evidence,
  quorum, key-separation, epoch, and authority faults through detection,
  diagnosis, guidance, verification, and regression coverage.

The terminal CI job consumes only same-run predecessor artifacts. It verifies a
real signed policy plus a 2-of-2 witness quorum, byte-compares the deterministic
checkride, proves no private key remains, and preserves the public evidence.

## Recovery Coverage Matrix slice

| Fault | Detection and evidence | Safest guidance | Machine verification | HoloDeck |
|---|---|---|---|---|
| Invalid policy signature | Ed25519 verification over canonical policy | Quarantine policy; obtain a fresh root signature | `PolicySignatureInvalid` | Covered |
| Expired/empty policy | Fixed reference time and exact one-step contract | Replace policy; never infer defaults | `PolicyExpired` / cardinality hold | Covered |
| Missing or duplicate witness | Exact identity set and 2-of-2 threshold | Restore independent evidence; never lower threshold | Quorum and identity checks | Covered |
| Shared witness key | SHA-256 public-key digests | Re-key one custodian before retry | Distinct digest requirement | Covered |
| Evidence or subject substitution | Exact SHA-256 bindings | Re-import the reviewed same-run artifacts | Policy and decision digest checks | Covered |
| Replayed decision | Exact epoch `1` | Obtain a fresh decision for the current ceremony | `WitnessEpochInvalid` | Covered |
| Authority escalation | Explicit false values in every decision | Reject and investigate the signer | Fail-closed authority scan | Covered |

## Prior-Art Field Report

Research was refreshed on December 8, 2026 and included source, tests,
documentation, release provenance, security posture, maintenance, dependency
weight, and licensing—not project descriptions alone.

| Candidate | What it supplies or teaches | Maturity / weight / security | License | Decision |
|---|---|---|---|---|
| [in-toto Witness v0.12.0](https://github.com/in-toto/witness/releases/tag/v0.12.0) | Signed policies, exact functionary identity, attestation collections, artifact flow, Rego predicates, and fail-closed verification | Active immutable signed release; roughly 23 MB Linux artifact. v0.12.0 contains coordinated fixes for failed policy signatures, zero-step policies, empty requirements, duplicate attestors, weak-hash comparison, timestamp EKU, and artifact-flow gaps | Apache-2.0 | **Adapt now; evaluate adoption later.** The hardening semantics are incorporated behind a TruePanel interface. Do not call same-run CI keys separately operated |
| [go-witness](https://github.com/in-toto/go-witness) | Replaceable Go policy library and structured rejection results | Strong tests and direct Witness use, but a large dependency graph including OPA, Sigstore, Kubernetes types, KMS, and tracing | Apache-2.0 | Build the narrow TruePanel contract now; revisit the library when real custodians and policies exist |
| [OPA v1.23.0](https://github.com/open-policy-agent/opa/releases/tag/v1.23.0) | Declarative policy, testing, profiling, signed bundles, and future Wasm compilation | Active immutable release dated Nov. 26, 2026; Linux binary about 62 MB. Recent security work tightened unsigned and misleading bundle-signature handling. `opa eval` does not itself verify bundle signatures | Apache-2.0 | Architectural inspiration only. Embedding 62 MB plus a second policy language is not justified for this fixed predicate |
| [Sigstore policy-controller](https://github.com/sigstore/policy-controller) | Admission-time signature/attestation policy and identity matching | Mature Kubernetes controller with substantial cluster and operational dependencies | Apache-2.0 | Reject for this increment: no Kubernetes admission path and no network authority is allowed |
| [Sigstore sigstore-go](https://github.com/sigstore/sigstore-go) | Rich bundle, trust-root, identity, timestamp, and transparency verification | Active, well tested, but broader than the exact offline receipt contract | Apache-2.0 | Revisit for real transparency bundles; avoid a second heavy verifier now |
| [CUE](https://github.com/cue-lang/cue) | Typed constraints and data validation | Active and capable, but does not provide the custody/signature ceremony by itself | Apache-2.0 | Useful schema inspiration, not a shortcut for witness custody |

### Incorporated shortcut

No third-party executable or source was copied. The implementation adapts the
security lessons from Witness v0.12.0: a policy with zero steps or requirements
cannot pass, policy signature failure cannot be ignored, duplicate witnesses do
not inflate quorum, every expected identity is checked, evidence uses SHA-256,
and authority remains explicitly denied. The interface is TruePanel-owned so a
real Witness, OPA/Wasm, or another policy engine can replace it later without
changing the evidence contract.

### Rejected paths

- A single same-run signature was rejected because it adds no custodian
  separation.
- Counting two identities backed by one key was rejected because it creates
  nominal rather than cryptographic independence.
- OPA signed bundles were not adopted because pre-production `opa eval` does not
  verify those signatures and the full binary is disproportionate here.
- policy-controller was rejected because adding Kubernetes admission or a
  network service would expand authority and attack surface.
- Calling the HoloDeck keys “external” or “production governed” was rejected;
  the UI and receipts retain this gap explicitly.

### Collaboration opportunity

The most promising collaboration is the **in-toto Witness / go-witness
maintainers**, especially around a minimal offline policy profile for small
appliances and homelabs. JT could approach the project about a documented mode
that accepts already-produced DSSE evidence, an offline signed policy, and
operator-held public keys without Archivista, KMS, Kubernetes, or tracing. No
maintainer was contacted during this work.

## Safety and remaining gaps

This is simulation and CI only. There were zero live calls, deployments,
service changes, storage or network mutations, hardware actions, unsafe
recoveries, or production trust promotions. Remaining gaps are separately
operated witnesses, named custodians, hardware-backed operator keys, root and
epoch rotation, real staging captures, revocation/transparency objects, and
physical commissioning.

The strongest next step is to place witness-alpha and witness-bravo on two
separately governed offline runners with operator-held hardware-backed keys,
then rehearse root rotation and one-witness loss against one sanitized external
staging bundle without changing the 2-of-2 policy.
