# AEGIS external DSSE conformance

## Outcome and safety boundary

This increment verifies the exact portable staging appraisal from the preceding
AEGIS job with a third implementation: `go-securesystemslib` v0.11.1. The
library runs only in development CI behind a TruePanel-owned adapter. It is not
a runtime dependency, an independently operated verifier, operator custody,
staging approval, production trust, deployment authority, or repair authority.

The Recovery Coverage Matrix reaches **110/110** with zero simulated gaps. A
ten-case HoloDeck corpus has one complete three-oracle path and nine fail-closed
contract paths. Five related signals produce at most one incident, reducing the
operator surface by **80%** while preserving each receipt and a sanitized Black
Box frame. The inherited fan-degradation proof remains shared cooling at sample
19 versus isolated thresholds at sample 46, a 27-sample lead.

## Verification architecture

The terminal CI job downloads the same-run staging subject and portable bundle,
then requires agreement among:

1. Python with the TruePanel OpenSSL adapter;
2. independent Go standard-library Ed25519/X.509 policy code; and
3. `go-securesystemslib/dsse` v0.11.1 behind a separate TruePanel policy
   adapter.

The external adapter delegates DSSE PAE and signature verification to the
upstream library but retains TruePanel's stricter one-signature cardinality,
exact subject, predicate, coverage, evidence, result, and authority rules. This
boundary matters: the upstream verifier is intentionally general-purpose and
may accept one valid signature among several, while this commissioning profile
requires exactly one. Duplicate signatures therefore fail in the wrapper even
when generic threshold verification could succeed.

The external receipt records the exact dependency, version, MIT license,
subject digest, seven held mutations, and all denied authorities. CI preserves
the third-oracle receipt, the three-oracle consensus receipt, and the HoloDeck
checkride. Dependency download occurs during the CI build; verification itself
uses local files and reports zero network calls.

## Prior-Art Field Report

| Candidate | Actual code/docs inspected | Capability and maturity | License / weight / security | Decision |
| --- | --- | --- | --- | --- |
| [go-securesystemslib v0.11.1](https://github.com/secure-systems-lab/go-securesystemslib/tree/v0.11.1) | `dsse/verify.go`, `dsse/verify_test.go`, signer/verifier interfaces, Ed25519 adapter, `go.mod`, signed tag and LICENSE | Direct DSSE PAE and threshold verification; active 2026 maintenance; extensive unit tests; used across in-toto/Sigstore-adjacent projects | MIT; small Go-only development dependency; exact signed tag; version requires Go 1.25 | **Adopt narrowly.** Pin the library as a third CI oracle and wrap all TruePanel policy behavior. |
| [in-toto Witness v0.12.0](https://github.com/in-toto/witness/releases/tag/v0.12.0) | policy verification documentation, release security notes, `go.mod`, LICENSE | Rich signed policy, attestation collection, Rego, timestamp and artifact tracing; actively hardened after disclosed verification issues | Apache-2.0; materially heavier CLI/library and policy surface | **Adapt later.** Best collaboration and independently operated verifier candidate once operators, keys, staging evidence, and custody exist. |
| [sigstore-go v1.4.1](https://github.com/sigstore/sigstore-go/releases/tag/v1.4.1) | verifier abstractions, bundle/trusted-material documentation, release notes, repository tests and license | Mature Sigstore bundle, identity, transparency and timestamp verification; active November 2026 release | Apache-2.0; expects richer Sigstore bundles/trust roots and a substantially larger dependency graph | **Architectural inspiration.** Adopt when real Fulcio/Rekor/TSA-style evidence exists; disproportionate for one ephemeral-key DSSE envelope. |
| [slsa-verifier](https://github.com/slsa-framework/slsa-verifier) | repository security/maintenance status and verifier scope | Strong provenance verification precedent, but focused on SLSA build provenance | Apache-2.0; repository archived **2026-12-02**, creating immediate abandoned-risk for a new dependency | **Reject.** Do not add a newly archived verifier to the trust path. |

### Provenance and obligations

The only incorporated third-party behavior is the pinned
`github.com/secure-systems-lab/go-securesystemslib` v0.11.1 module. Its MIT
notice is preserved in
`development/interop/go-securesystemslib-oracle/LICENSE.go-securesystemslib`
and summarized in `THIRD_PARTY_NOTICES.md`. No upstream source, fixtures, keys,
credentials, services, or security defaults were copied or weakened. The
adapter and tests are TruePanel-owned and deliberately replaceable.

### Most promising collaboration

The in-toto Witness maintainers are the strongest people for JT to approach.
They can advise on translating this exact subject/predicate policy into a
separately operated Witness policy and on avoiding the signature, identity,
timestamp, empty-policy, and quorum pitfalls hardened in v0.12.0. Contacting
them is intentionally left to JT.

## Failed paths and open risks

- Treating a third library in the same CI runner as independent custody was
  rejected; it proves interoperability only.
- Importing Witness or sigstore-go now was rejected because their trust and
  policy surfaces exceed the available evidence and governance.
- Delegating TruePanel's one-signature and commissioning predicate rules to a
  generic DSSE verifier was rejected; policy remains explicit and fail closed.
- `slsa-verifier` was rejected after its December 2 archive event.
- Local Go execution remains unavailable in this workspace, so hosted CI is
  authoritative for compilation and the live third-oracle run.
- Three implementations still share one CI operator, ephemeral signing key,
  subject artifact, and workflow. They do not prove operator independence,
  durable key custody, external availability, or non-equivocation.

## Reproduction

```bash
python -m truepanel.holodeck.aegis_external_dsse_conformance \
  --subject docs/evidence/aegis-staging-commissioning-dossier-checkride-v1.json
pytest -q tests/test_aegis_external_dsse_conformance.py
python -m truepanel.hangar validate --root .
node --check truepanel/web/static/reliability-view.js
```

## Strongest next step

Translate the exact predicate into a signed Witness policy and have a separately
operated verifier evaluate an operator-signed, sanitized staging bundle with
governed public keys. Preserve its receipt beside the three local verdicts, but
do not promote trust until custody, revocation, transparency, and physical
commissioning gates are independently satisfied.
