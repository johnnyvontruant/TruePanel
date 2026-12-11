# AEGIS governed policy-root rotation

## Outcome

AEGIS can now advance its signed recovery-policy root from version 1 to version 2
without trusting either generation alone. The successor root must be signed by the
predecessor key and by its own new key, versions must be contiguous, the exact
predecessor digest is bound, and the old key must be explicitly revoked and absent
from the active set. Python/OpenSSL and an independently written Go standard-library
evaluator must agree on the policy and both roots before the rehearsal receipt can
pass.

This is governed *mechanism*, not governed custody. The two implementations run in
one CI provider with ephemeral software keys. Separately operated custodians,
hardware-backed keys, multi-person approval, independently captured staging evidence,
and physical commissioning remain explicit gaps. The receipt grants no operational
authority.

## Recovery Coverage Matrix

| Fault | Detection and evidence | Probable cause | Safest action | Machine verification | HoloDeck coverage |
|---|---|---|---|---|---|
| Predecessor policy consensus held | Preserved TP-EXP-0084 receipt | The policy entering rotation is not already implementation-diverse | Keep root v1 and repair predecessor evidence | Predecessor status and policy digest must match | `predecessor-consensus-held` |
| Old-root signature invalid | Python and Go signature receipts | Unauthorized or corrupted successor proposal | Quarantine root v2 and keep root v1 | Verify root v2 with root-v1 key | `predecessor-threshold-signature-invalid` |
| New-root signature invalid | Python and Go signature receipts | Successor lacks proof of new-key possession | Quarantine root v2 | Verify root v2 with its declared new key | `successor-threshold-signature-invalid` |
| Version skips | Version pair `[1,2]` | Rollback, freeze bypass, or missing intermediate metadata | Fetch or reconstruct the missing generation offline | Require exactly predecessor version plus one | `noncontiguous-root-version` |
| Predecessor substitution | Canonical root-v1 SHA-256 | Root v2 was built against another history | Preserve both roots and reject the branch | Root-v2 predecessor digest equals exact root v1 | `predecessor-digest-mismatch` |
| Root key reuse | Public-key digests | A nominal rotation did not change control | Generate a distinct successor key; never lower thresholds | Old and new digests differ | `root-key-reuse` |
| Revocation omitted | Root-v2 revoked-key set | Old authority remains usable indefinitely | Add explicit old-key revocation and re-sign both thresholds | Old digest appears exactly in revoked set | `old-root-revocation-missing` |
| Revoked key remains active | Root-v2 active and revoked sets | Ambiguous or unsafe overlap | Remove the old key from active authority | Sets are disjoint; successor is sole active key | `revoked-root-still-active` |
| Successor expired | Root-v2 expiry | Stale ceremony output | Produce a fresh bounded proposal | Fixed verification time precedes expiry | `successor-root-expired` |
| Implementations disagree | Paired Python and Go receipts | Parser, canonicalization, crypto, or policy defect | Prefer neither result; preserve the counterexample | Exact digest, key, version, and authority consensus | `implementation-disagreement` |
| Authority escalation | Receipt authority fields | Verification attempted to become an actuator | Reject and remove the authority-bearing behavior | Deployment, mutation, runtime, trust, and hardware authority false | `authority-escalation` |
| Healthy dual-threshold rotation | Four signature checks and exact paired receipts | A contiguous, explicitly revoked successor is authentic | Preserve public roots and receipts; do not promote production trust | All predicates pass in both implementations | `dual-threshold-root-continuity` |

The universal matrix advances to **146 / 146 covered**. Twelve deterministic
scenarios produce one rehearsal and eleven expected holds. Eight related signals
correlate to at most one evidence-backed incident, reducing eight independent alerts
by **88%**. The inherited fan-degradation scenario still identifies shared cooling
at sample 19 versus isolated thresholds at sample 46, a 27-sample lead.

## Architecture and CI contract

- The public bundle carries the existing signed policy plus root v1, root v2, both
  public keys, one root-v1 self-signature, and root-v2 predecessor and successor
  signatures. Every private key is deleted before artifact preservation.
- Python/OpenSSL supplies one verifier. The replaceable Go oracle uses only
  `crypto/ed25519`, `crypto/x509`, `encoding/json`, `crypto/sha256`, and other Go
  standard packages; it has no module dependency, network client, or runtime service.
- Eight Go mutations must hold before its receipt is emitted. A separate consensus
  adapter requires the existing policy-witness-diversity receipt and exact agreement
  on versions, roots, policy, active key, revoked key, safety, and authority.
- CI consumes same-run artifacts, preserves both receipts and the consensus receipt,
  regenerates the deterministic checkride, and fails on any difference.

## Prior-Art Field Report

Research and source inspection were refreshed on 2026-12-10.

| Candidate | Actual code or documentation inspected | What it supplies or teaches | Maturity, fit, and weight | License / obligations | Build-versus-adopt recommendation |
|---|---|---|---|---|---|
| [TUF specification](https://theupdateframework.github.io/specification/latest/) and [python-tuf](https://github.com/theupdateframework/python-tuf) | Root update workflow; `trusted_metadata_set.py` `update_root`; root rotation, threshold-bump, expiry, and version tests | The decisive shortcut: every immediate successor is verified by the old threshold and then by its own threshold, with exact sequential versions | CNCF Graduated model and production-stable reference implementation; full updater, fetching, targets, and metadata graph are unnecessary here | python-tuf is `MIT OR Apache-2.0`; no code, schema, binary, or dependency copied | **Adapt the dual-threshold and sequential-history semantics behind a TruePanel interface.** |
| [Sigstore root-signing](https://github.com/sigstore/root-signing) | `playbooks/ORCHESTRATION.md`, signing-event PR flow, staged metadata checks, client tests, key-folder removal, and five-keyholder ceremony | Concrete human ceremony precedent: threshold keyholders, staged changes, explicit removal, review branches, and client validation before publication | Actively operated public trust root; excellent future custody model, but its GitHub/TUF publication machinery is outside this offline rehearsal | Apache-2.0; no source or workflow copied | **Adapt ceremony controls later; approach maintainers with the fixture.** |
| [Witness policy](https://github.com/in-toto/witness/blob/main/docs/concepts/policy.md) | Signed DSSE policy format, expiry, attestors, and recent policy-signature security advisory behavior | Confirms that policy authenticity and expiry are first-class, while root lifecycle must be supplied outside the policy document | Active CNCF in-toto project and closest policy ecosystem; full CLI, OPA, KMS, tracing, and attestor graph are excessive tonight | Apache-2.0; no code or binary copied | **Keep the compact adapter and pursue future interoperability, not embedding.** |
| [SPIFFE trust bundles](https://spiffe.io/docs/latest/spiffe-specs/spiffe_trust_domain_and_bundle/) and [federation](https://spiffe.io/docs/latest/spiffe-specs/spiffe_federation/) | Monotonic `spiffe_sequence`, add-before-use rotation, trust-domain separation, and removal only after old credentials expire | Strong model for future independently operated custodian domains and overlap windows | Mature identity standard; live bundle delivery and workload identity are unrelated dependency weight | Apache-2.0 ecosystem; no implementation incorporated | **Adapt sequence and domain-separation ideas when real custodians exist.** |
| [Notary Project](https://notaryproject.dev/) | Trust-policy and key-management architecture | Useful artifact-signing precedent, but not a direct two-generation recovery-policy root ceremony | Mature adjacent ecosystem; OCI focus and plugin surface do not fit this fixed offline contract | Apache-2.0 components; attribution needed if incorporated | **Architectural reference only.** |
| [Uptane Standard](https://uptane.org/docs/standard/uptane-standard) | TUF-derived compromise resilience and ECU update roles | Shows how root continuity scales to safety-sensitive fleets | Strong safety precedent, but automotive roles, repositories, and deployment authority are the wrong platform and scope | Standard and implementations vary; no code adopted | **Reject integration; retain the safety lesson.** |

### Incorporated shortcut and provenance

TruePanel incorporated one architectural shortcut: TUF's immediate-predecessor plus
successor threshold rule, expressed in original TruePanel data structures and in two
original evaluators. The Sigstore ceremony, Witness signed-policy model, and SPIFFE
sequence/domain rules informed explicit future gaps. No third-party code, schema,
binary, generated fixture, or dependency was incorporated, so this increment adds no
third-party notice. Both evaluators are wrapped by TruePanel-owned receipt interfaces
and can be replaced independently.

### Rejected and failed paths

- Trusting only root v2's self-signature was rejected because an attacker can create a
  self-consistent replacement root.
- Trusting only root v1's signature was rejected because it does not prove possession
  of the successor private key.
- Allowing version jumps was rejected because skipped metadata can conceal revocation
  or threshold changes.
- Keeping the old key active during this fixed two-version fixture was rejected because
  it makes revocation ambiguous; future overlap needs a separately modelled expiry rule.
- Importing python-tuf was rejected because transport, metadata roles, and dependency
  weight do not shorten this compact offline contract enough to justify the surface.
- Embedding Sigstore root-signing, Witness, Notary, SPIFFE, or Uptane was rejected
  because each would import a control plane or domain model without creating separate
  operator custody.
- Calling ephemeral software keys “governed” or “hardware-backed” was rejected. The
  UI and receipt keep separately operated custodians at zero.
- The local `/usr/bin/go` is not the Go toolchain; compilation is delegated to the
  pinned hosted toolchain while local tests statically enforce the zero-dependency and
  zero-network boundary.

### Collaboration opportunity

The strongest collaboration opportunity is a joint review with python-tuf and Sigstore
root-signing maintainers: ask whether this compact NAS recovery-policy fixture is useful
as a cross-language ceremony corpus, and how they would extend it to threshold >1,
offline hardware keys, emergency revocation, and operator separation. Witness
maintainers are the next-best contact for mapping the resulting root chain to signed
policy distribution. JT would make any approach; no maintainer was contacted and
nothing was posted externally.

## Safety and strongest next step

This is deterministic simulation and CI evidence only. It performs no live-host read,
network verification, deployment, service change, storage operation, or hardware
action. It does not modify or promote production trust.

The strongest next step is a reviewed, threshold-greater-than-one ceremony performed
by separately operated offline custodians with hardware-backed keys. Feed only the
resulting public bundle into these exact Python and Go verifiers, preserve independent
receipts, and require their consensus before considering any staging trust promotion.
