# AEGIS policy-root approval quorum

## Outcome

This increment adds a fail-closed **approval ceremony rehearsal** around the exact
root-v2 bytes produced by TP-EXP-0085. Five distinct public keys are authorized and
three unique valid signatures are required over one canonical, digest-bound,
generation-1 manifest. Duplicate keys or signatures, unauthorized signers, root
substitution, threshold downgrade, expiry, and authority escalation all hold.

This does not claim five independent people or devices. All keys are ephemeral,
software-generated, and created in one CI custody boundary; separately operated
custodians remain **0**. Private keys are deleted before public evidence is preserved.

## Recovery Coverage Matrix

| Fault | Detection/evidence | Probable cause | Safest action | Machine verification | HoloDeck case |
|---|---|---|---|---|---|
| Predecessor rotation held | TP-EXP-0085 receipt | Root continuity is unresolved | Keep root v1; reject ceremony | Exact predecessor status | `predecessor-rotation-held` |
| Fewer than three approvals | Unique valid count | Custodian unavailable or signature missing | Wait or restart; never lower threshold | `valid_unique_signers >= 3` | `two-of-five-insufficient` |
| Invalid approval | Per-signature OpenSSL verdict | Corruption or wrong private key | Quarantine signature and manifest | Signature over exact canonical manifest | `invalid-third-signature` |
| Duplicate signer | Key digest seen twice | One custodian counted more than once | Deduplicate and obtain another signer | Unique digest set | `duplicate-signer` |
| Unauthorized signer | Signature key absent from roster | Roster substitution or wrong ceremony | Reject; verify intended roster | Signer digest membership | `unauthorized-signer` |
| Root substitution | Root-v2 SHA-256 mismatch | Proposal changed after review | Restart ceremony over exact root | Manifest digest equals root bytes | `root-substitution` |
| Generation skip | Generation not one | Replay or missing ceremony history | Restore expected generation | Exact generation predicate | `generation-skip` |
| Duplicate roster key | Five slots but fewer identities | False quorum capacity | Rebuild roster with unique keys | Sorted set equals five entries | `duplicate-roster-keys` |
| Threshold downgrade | Threshold not three | Availability-driven weakening | Reject and retain 3-of-5 | Exact threshold policy | `threshold-downgrade` |
| Expired ceremony | Fixed-time expiry check | Stale approvals | Begin a fresh bounded round | Expiry after reference time | `expired-ceremony` |
| Authority policy removed | Denied-authority list mismatch | Ceremony attempts operational promotion | Reject proposal | Exact denial list | `authority-policy-removed` |
| Healthy quorum | Three unique signatures plus predecessor | One proposal has sufficient simulated approvals | Preserve public receipt; do not deploy | All predicates pass | `three-of-five-unique-quorum` |

The universal matrix advances to **158 / 158 covered**. Twelve deterministic
scenarios yield one rehearsal and eleven expected holds. Nine signals correlate to at
most one incident, reducing nine independent alerts by **89%**. The fan-degradation
proof remains sample 19 versus isolated threshold sample 46, a 27-sample lead.

## Architecture and CI contract

- The ceremony manifest binds root-v2 SHA-256, generation, five sorted key digests,
  threshold three, expiry, and the existing denied-authority set.
- Five Ed25519 keypairs are generated; three signatures are retained in a public
  approval bundle and every private key is deleted.
- Python/OpenSSL verifies each signature. The job consumes the same-run
  implementation-diverse root-rotation receipt and exact root-v2 artifact.
- CI byte-compares the deterministic checkride, rejects any private-key artifact, and
  preserves only the manifest, approvals, public keys, receipt, and Black Box evidence.
- A second independent quorum implementation remains an explicit gap; the predecessor
  root itself is still checked by both Python and Go.

## Prior-Art Field Report

Research and source inspection were refreshed on 2026-12-11.

| Candidate | Actual material inspected | Lesson or supplied capability | Maturity / fit / dependency | License notes | Recommendation |
|---|---|---|---|---|---|
| [TUF specification](https://theupdateframework.github.io/specification/latest/) | Root threshold workflow and unique-KEYID counting | A key contributes at most once; availability never justifies threshold reduction | CNCF Graduated and exact semantic fit; full updater is unnecessary | Specification plus MIT/Apache-2.0 python-tuf; no code copied | **Adapt unique threshold semantics.** |
| [Sigstore root-signing orchestration](https://github.com/sigstore/root-signing/blob/main/playbooks/ORCHESTRATION.md) | Current playbook SHA `9d3e1b6`: five YubiKey keyholders, default threshold three, ceremony branch, staged metadata, client validation, key-folder revocation | Best concrete operational shortcut and direct 3-of-5 precedent | Actively operated public trust root; GitHub/KMS/YubiKey machinery is too heavy for simulation | Apache-2.0; no workflow or source copied | **Adapt ceremony shape; collaborate before real custody.** |
| [Sigstore threat model](https://docs.sigstore.dev/about/security/) | 3-of-5 geographically and organizationally distributed offline root holders | Clarifies that key count alone is not custodian independence | Mature deployment evidence; requires real organizations and devices | Documentation; no code adopted | **Keep custody count at zero until commissioned.** |
| [Uptane Standard 2.1](https://uptane.org/docs/latest/standard/uptane-standard) | Unique public-key identifiers, thresholds, root revocation, dual repository verification | Strong safety-domain precedent for key/role separation and cross-source agreement | Mature automotive model; ECU/director roles are wrong platform weight | Standard; implementations vary | **Architectural inspiration only.** |
| [RSTUF ceremony guide](https://repository-service-tuf.readthedocs.io/en/v0.3.2/guide/general/keys.html) | Explicit example of five root keys with configurable threshold and offline operations | Useful operator-facing explanation of key count versus threshold | Active service tooling, but deployment/service setup exceeds this fixed fixture | Apache-2.0 ecosystem; no component imported | **Reuse the vocabulary, not the service.** |
| [Witness signed policy](https://github.com/in-toto/witness/blob/main/docs/concepts/policy.md) | Signed DSSE policy and expiry model | Future carrier for ceremony receipts, not a root-key ceremony itself | Active CNCF project; embedding adds unrelated policy/attestor surface | Apache-2.0; no code copied | **Future interoperability target.** |

### Build versus adopt and provenance

The legitimate shortcut is Sigstore's ceremony architecture combined with TUF's
unique-key threshold rule. TruePanel expressed those rules in original, compact
interfaces around its existing OpenSSL adapter. No third-party code, schema, binary,
fixture, service, or dependency was incorporated, so there is no third-party notice.

### Rejected and failed paths

- Counting three signatures from one key was rejected; one key counts once.
- A 2-of-5 fallback was rejected because availability must not weaken policy.
- Signing only a human-readable summary was rejected; approvals bind exact root bytes.
- Calling five ephemeral keys five custodians was rejected; custody remains zero.
- Importing Sigstore root-signing, RSTUF, or Uptane was rejected because their service,
  KMS, hardware, and domain machinery would not create real independence here.
- Automatic publication after quorum was rejected; the receipt grants no mutation or
  deployment authority.

### Collaboration opportunity

Sigstore root-signing maintainers are the strongest collaboration target for review of
the ceremony state machine, defunct-round handling, and future hardware-key evidence.
python-tuf maintainers are the best second review for threshold and unique-key edge
cases. JT could approach them with this sanitized fixture; nobody was contacted.

## Safety and strongest next step

No live host, service, storage, network, or hardware path is used. No deployment or
trust promotion occurs. The strongest next step is an independently implemented
quorum verifier, followed by a real threshold ceremony using separately operated,
hardware-backed custodians and human-reviewed identities.
