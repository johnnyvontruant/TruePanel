# AEGIS portable evidence consensus

## Outcome

This increment exports the exact staging-commissioning checkride as a signed
DSSE envelope containing an in-toto Statement v1. The statement binds the
predecessor bytes by SHA-256, carries a TruePanel-owned commissioning predicate,
and repeats every operational authority denial. An ephemeral Ed25519 key signs
the DSSE pre-authentication encoding; only the public key and sanitized receipts
survive the HoloDeck run.

Two implementation-diverse oracles must agree before the result is called
`PORTABLE_EVIDENCE_CONSENSUS_REHEARSED`: Python coordinates OpenSSL verification,
while a dependency-free Go oracle independently decodes DSSE, verifies Ed25519
with `crypto/ed25519`, matches the in-toto subject, and evaluates the policy.
Disagreement fails closed. This is portable evidence, not staging or production
trust, and it grants no deployment, runtime, network, storage, or hardware authority.

The Recovery Coverage Matrix advances from 88/88 to 100/100. One positive and
eleven negative HoloDeck paths cover missing, duplicate, and corrupt signatures;
subject and predicate substitution; coverage and evidence downgrades; unsafe
recovery; result and authority escalation. Four signals correlate into at most
one incident, a 75% operator-alert reduction. The cooling proof remains sample
19 versus isolated thresholds at sample 46, a 27-sample lead.

## Architecture and CI contract

The envelope is deliberately standard-shaped: `application/vnd.in-toto+json`,
DSSE PAE, Statement v1, one exact SHA-256 subject, and a versioned predicate URI.
TruePanel owns the predicate policy and both oracle interfaces, so OpenSSL or the
Go implementation can be replaced without changing Mission Control. CI generates
a fresh key and envelope, runs both verifiers over the same bytes, requires exact
subject and authority agreement, and preserves the envelope, public key, both
receipts, consensus receipt, and deterministic checkride as review artifacts.

Private keys remain temporary. The job has no network calls after checkout and
language setup, performs no endpoint discovery, and cannot promote trust. Adding
an actionable alert to this increment requires a recovery action, verification
criteria, a HoloDeck scenario, and a sanitized Black Box frame; otherwise the
100/100 deterministic checkride changes or fails.

## Prior-Art Field Report

Specifications, documentation, licenses, implementation source, and tests were
inspected on 2026-12-05.

| Candidate | What it supplies | Maturity, fit, dependency, security, and test posture | License / obligation | Recommendation |
|---|---|---|---|---|
| [DSSE specification](https://github.com/secure-systems-lab/dsse) and [protocol](https://github.com/secure-systems-lab/dsse/blob/master/protocol.md) | Authenticated payload type, base64 envelope, and length-framed PAE that avoids JSON canonicalization as a security dependency | Stable, broadly used by in-toto and Sigstore, small enough to implement exactly; key management is explicitly out of scope | Apache-2.0 specification; cite it, preserve notices if specification text or code is redistributed | **Adopt the wire contract and PAE; keep key policy TruePanel-owned.** |
| [in-toto Attestation Statement/Envelope](https://github.com/in-toto/attestation/blob/main/spec/v1/envelope.md) and [validation model](https://github.com/in-toto/attestation/blob/main/docs/validation.md) | Exact artifact-subject matching after signature verification, typed predicates, and a portable Statement v1 | Active OpenSSF/CNCF ecosystem, strong schema/tests, direct fit; generated bindings would add unnecessary weight | Apache-2.0; preserve notices for copied code/schema | **Adopt Statement v1 semantics without vendoring bindings.** |
| [go-securesystemslib DSSE](https://github.com/secure-systems-lab/go-securesystemslib/tree/main/dsse) | Production Go envelope signer/verifier, threshold support, PAE, key IDs, and interoperability tests | Current releases and many dependents; mature shortcut, but importing the same DSSE implementation into both sides would weaken implementation diversity | MIT; copyright/license notice required when copied or redistributed | **Use as a conformance reference; retain the smaller standard-library oracle.** |
| [in-toto Witness](https://github.com/in-toto/witness) | Attest/verify CLI, policy engine, air-gap distribution, Sigstore and RFC 3161 integration | Maintained CNCF project with broad integrations and tests; promising external custody verifier, but OPA/keyless/storage features exceed this offline fixture | Apache-2.0 | **Best collaboration/adoption candidate for a later external verifier.** |
| [Sigstore Cosign attest/verify](https://github.com/sigstore/cosign/blob/main/doc/cosign_verify-attestation.md) | DSSE in-toto signing, key and keyless verification, CUE/Rego policy, OCI storage | Mature and security-reviewed, but registry, Fulcio/Rekor, identity, and OCI assumptions are not needed for a NAS-local appraisal | Apache-2.0 | **Adapt verification layering; defer runtime adoption.** |
| [Sigstore policy-controller](https://github.com/sigstore/policy-controller) | Enforced admission based on verified signatures and attestations plus policy testing | Active and well-tested, but Kubernetes admission is the wrong platform and would imply authority AEGIS must not hold | Apache-2.0 | **Reject runtime integration; study its fail-closed policy tests.** |
| [slsa-verifier](https://github.com/slsa-framework/slsa-verifier) | Builder identity, source, branch, and provenance-policy checks over signed attestations | Real verifier with useful patterns, but its repository now states it is no longer actively maintained and it is SLSA-builder-specific | Apache-2.0 | **Reject dependency; retain exact-identity policy ideas only.** |

## Adopted, adapted, and rejected work

No third-party source, generated binding, library, fixture, key, credential, or
service was copied or added. The envelope field names, PAE algorithm, Statement
shape, and validation order implement the public DSSE and in-toto specifications.
All predicate policy, adapters, scenarios, receipts, UI, and Go/Python code are
TruePanel-owned. Go uses only its standard library; Python wraps the existing
OpenSSL executable behind a replaceable interface.

Rejected paths:

- Trusting a detached JSON summary was rejected; the signature authenticates the
  payload type and exact Statement bytes, and the Statement binds exact predecessor bytes.
- Reusing one DSSE library in both oracles was rejected because shared defects
  would undermine the point of independent consensus.
- Multiple or missing signatures, unknown payload/predicate types, malformed
  payloads, coverage loss, source loss, and any authority escalation fail closed.
- A committed private fixture key was rejected. CI and HoloDeck generate an
  ephemeral Ed25519 key and remove it before preserving artifacts.
- Witness, Cosign, Rekor, Fulcio, OPA, and policy-controller were not installed;
  their runtime surface and platform assumptions are disproportionate here.
- `slsa-verifier` was rejected because its maintainers now mark it inactive and
  its builder-provenance policy is not this commissioning predicate.

## Collaboration opportunity and remaining gaps

The strongest outreach opportunity for JT is the in-toto Witness maintainers:
offer the small commissioning predicate and negative interoperability corpus and
ask whether Witness policy can serve as a third, externally operated verifier
without implying deployment authority. DSSE/go-securesystemslib maintainers are
the next-best reviewers for PAE and cross-language corpus conformance. No one was
contacted and nothing was posted.

Remaining gaps are operator-held keys, independent verifier custody, real SCT/
checkpoint and OCSP/CRL material, separately operated staging captures, governed
root rotation, and an approved physical commissioning plan. No live capture or
deployment was attempted. The strongest next step is to validate the same bundle
with an externally operated Witness policy and an operator-supplied public key,
still using sanitized read-only staging evidence and a separate approval gate.
