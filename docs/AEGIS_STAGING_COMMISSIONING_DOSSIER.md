# AEGIS staging commissioning dossier

## Outcome

This increment turns the endpoint-identity rehearsal into an import-only staging
commissioning decision. A canonical dossier binds the exact predecessor manifest
and checkride, three endpoint certificate subjects, one target digest, three
independent evidence sources, a fixed validity window, and explicit authority
denials. The dossier has its own purpose-scoped signature. Certificate
transparency, revocation, and sanitized read-only replay evidence each have a
separate signer and statement. An RFC 3161 token timestamps the exact
digest-only signature bundle.

The successful result is deliberately named `STAGING_COMMISSIONING_CANDIDATE_REHEARSED`.
It is not production trust and grants no deployment, runtime, mutation, storage,
network, or hardware authority. HoloDeck generates all keys and evidence in a
temporary directory and retains only sanitized verdicts and digests.

The checkride contains one complete candidate and seventeen fail-closed paths.
The Recovery Coverage Matrix advances from 70/70 to 88/88. Five related signals
produce at most one operator-facing incident, an 80% alert reduction, while all
component verdicts remain in the Black Box frame. The original shared-cooling
proof remains sample 19 versus isolated thresholds at sample 46, a 27-sample
lead.

## Architecture

The TruePanel-owned dossier is the appraisal policy and reference-value set.
Imported statements must match its digest, generation, source identity, signing
key, freshness window, endpoint subjects, and authority floor. The CT adapter
verifies RFC 9162 domain-separated Merkle inclusion proofs for all three exact
certificate subjects. The revocation statement requires three fresh `GOOD`
appraisals over those same certificate digests. The replay statement requires
the exact target digest from each endpoint, only `GET` or `HEAD`, HTTP 200, no
credential, zero mutations, and explicit sanitization.

This separation follows the RATS distinction between evidence, verifier-owned
appraisal, and an attestation result. It also preserves the in-toto rule that a
signed statement must match an exact subject, rather than trusting a detached
summary. The local result remains a candidate ticket that a future independent
verifier can reproduce; it is never an actuator command.

## Prior-Art Field Report

Specifications, source, documentation, and current project state were inspected
on 2026-12-04.

| Candidate | What it teaches or supplies | Capability, maturity, fit, dependency and security posture | License / obligation | Build versus adopt |
|---|---|---|---|---|
| [RATS architecture, RFC 9334](https://www.rfc-editor.org/rfc/rfc9334.html) | Separate raw evidence, verifier appraisal, signed attestation results, relying-party policy, reference values, and freshness | Mature IETF architecture and the best semantic fit; deliberately format-neutral and adds no package | IETF standard; cite it | **Adopt role separation and default-deny appraisal semantics.** |
| [in-toto Statement and validation model](https://github.com/in-toto/attestation/blob/main/docs/validation.md) | Match signed predicates to exact artifact subjects and recognized attesters before policy evaluation | Maintained OpenSSF/CNCF ecosystem with strong tests and broad tool support; a complete DSSE dependency is unnecessary for the existing SSHSIG boundary | Apache-2.0; notices required if code is redistributed | **Adapt subject/predicate binding; retain the replaceable TruePanel envelope.** |
| [Sigstore bundle](https://github.com/sigstore/protobuf-specs/blob/main/protos/sigstore_bundle.proto) and [client verification specification](https://github.com/sigstore/architecture-docs/blob/main/client-spec.md) | Collocate signatures, certificates, transparency material, RFC 3161 timestamps, and offline verification inputs; fail closed when verification material disagrees | Mature, actively maintained and excellent future interchange format; Fulcio/Rekor/protobuf/TUF trust-root lifecycle is excessive for an offline NAS fixture | Apache-2.0; preserve notices for copied schemas/code | **Adapt verification-material layering and timestamp ordering; defer wire-format adoption.** |
| [SCITT architecture, RFC 9943](https://www.rfc-editor.org/rfc/rfc9943.html) | Transparent signed statements, registration policies, receipts, and auditable supply-chain evidence | Standards Track as of June 2026 and promising for later external registration; a transparency service is not required to prove bounded local admission | IETF standard; cite it | **Architectural inspiration; do not claim a SCITT receipt.** |
| [Certificate Transparency v2, RFC 9162](https://www.rfc-editor.org/rfc/rfc9162.html) | Domain-separated Merkle leaves/nodes and exact inclusion-proof verification | Normative algorithm already implemented and tested in TruePanel transparency custody; zero new dependency or network access | IETF standard; no code copied | **Reuse the existing owned verifier for dossier subjects.** |
| [Open Policy Agent in-toto Rego](https://github.com/open-policy-agent/in-toto-rego) | Reproducible policy evaluation can emit a portable signed ticket after checking a graph of attestations | Strong architecture and Apache-2.0 ecosystem, but the project describes work in progress and would add OPA/Rego plus a second policy language | Apache-2.0 | **Track as a future independent policy oracle; do not embed now.** |
| [Sigstore policy-controller](https://github.com/sigstore/policy-controller) | Admission policies over signed attestations and supply-chain identities | Mature Kubernetes-oriented enforcement; wrong platform and dangerous if confused with TruePanel deployment authority | Apache-2.0 | **Study admission boundaries only; reject runtime integration.** |
| [Cert Spotter](https://github.com/SSLMate/certspotter) | Independent CT monitoring, authorization lists, expiry, and unexpected issuance detection | Maintained and useful once real public staging names exist; its daemon, network state, and MPL boundary are unnecessary for this fixture | MPL-2.0; file-level copyleft for modified distributed files | **Future external evidence producer; no code reuse.** |
| [OpenSSL OCSP verification](https://docs.openssl.org/master/man1/openssl-ocsp/) | Exact certificate-status response, explicit responder, chain/EKU, and freshness verification | Mature, already wrapped elsewhere in TruePanel; actual endpoint OCSP/CRL objects do not yet exist | Apache-2.0 executable; no source copied | **Use for the later real importer; this increment admits signed status appraisals only.** |

## Adopted and adapted work

No third-party source, schema, fixture, key, credential, service, or dependency was
added. The implementation reuses TruePanel's existing OpenSSH verifier, RFC 3161
adapter, and RFC 9162 Merkle proof code. RATS roles, in-toto subject matching,
Sigstore bundle layering, SCITT receipt separation, and OPA's reproducible-ticket
idea were adapted as design rules. The dossier, evidence statements, appraisal,
incident correlation, UI, HoloDeck scenarios, and tests are TruePanel-owned and
replaceable.

## Rejected candidates and failed approaches

- A signed dossier alone was rejected; each CT, revocation, and replay source has
  its own purpose-bound signer and exact subject.
- URLs, booleans, or human screenshots were rejected as evidence. The imported
  statements bind exact certificate and target digests.
- A CT root without an inclusion path was rejected. All three subjects require
  RFC 9162 proof verification.
- Treating `GOOD` as a raw OCSP result was rejected. This increment labels it a
  signed appraisal; real DER OCSP/CRL validation remains a separate gate.
- A replay using credentials, mutation methods, changed targets, or unsanitized
  material was rejected.
- Signer-asserted time was rejected; RFC 3161 covers the exact dossier and
  evidence-signature bundle.
- Sigstore, Rekor, Fulcio, OPA, in-toto-rego, policy-controller, and Cert Spotter
  were not installed because their services, policy runtimes, or platform scope
  are disproportionate to a deterministic offline importer.
- A successful rehearsal was not named `trusted` or `commissioned`; it is only a
  staging candidate and every operational authority remains false.

## Collaboration opportunity

The strongest outreach opportunity for JT is an in-toto/Sigstore commissioning
predicate and small interoperability corpus: one signed policy dossier, three
independently signed evidence predicates, exact certificate/target subjects,
RFC 9162 inclusion proofs, an RFC 3161 bundle timestamp, and negative subject,
freshness, duplicate-source, and authority-escalation cases. RATS or SCITT
maintainers could advise how to represent the candidate appraisal result without
implying authorization. No maintainer was contacted and nothing was posted.

## Safety and remaining gaps

All evidence is generated offline in HoloDeck. No DNS lookup, socket, HTTP/TLS
request, endpoint, CT log, OCSP responder, CRL distribution point, TSA service,
credential, system trust store, host, service, pool, disk, boot task, fan, LCD,
LED, or network device was touched. Production trust and every operational
authority remain false.

The remaining gates are real operator and verifier custody, actual SCT/checkpoint
and OCSP/CRL objects, independently sourced RFC 3161 evidence, three separately
operated staging captures, governed trust-root rotation, and an approved physical
commissioning plan. The strongest next step is a format-compatible external
evidence importer plus a second independent policy oracle over a sanitized,
operator-supplied staging bundle. Any live capture or deployment remains a
separate explicit approval gate.
