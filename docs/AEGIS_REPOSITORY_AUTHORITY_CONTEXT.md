# AEGIS repository authority context

Date: 2026-12-18

Experiment: TP-EXP-0093

Branch: `feature/aegis-repository-authority-context`

Safety: simulation and hosted CI only; **NO DEPLOY**

## Outcome

AEGIS now requires each verified runner certificate to name the expected GitHub
owner URI, immutable owner identifier, and public repository visibility at signing.
The normalized field names are `sourceRepositoryOwnerIdentifier` and
`sourceRepositoryVisibilityAtSigning`; the deliberately unsupported future fields
are `deploymentEnvironment` and raw token subject.
The two signed receipts must agree on all three claims before the recovery path is
rehearsed. This closes a namespace-transfer and visibility-flip ambiguity without
retaining an OIDC bearer token, copying a certificate parser, or adding a runtime
dependency.

It does **not** prove independent administration. The owner and repository still
control the caller and reusable builder. It also does not yet prove the raw token
subject or absence of a deployment environment: the GitHub CLI revision inspected
for this run uses `sigstore-go` v1.4.2, whose certificate summary stops at Fulcio
OID `.22` and does not expose the newer `deploymentEnvironment` or token-subject
extensions. Those gaps remain machine-visible instead of being reconstructed from
workflow variables.

## Recovery Coverage Matrix increment

| Fault | Detection and evidence-backed diagnosis | Safest recovery guidance | Machine verification | HoloDeck regression |
|---|---|---|---|---|
| Owner URI substituted | Signed owner URI differs from `https://github.com/johnnyvontruant` | Quarantine both receipt/bundle pairs; confirm current repository identity; rerun | Exact certificate equality on both receipts | `repository-owner-uri-substitution` |
| Immutable owner ID substituted | Signed owner ID differs from `50461284` | Treat the name as insufficient; resolve the current owner ID through GitHub; rerun | Exact stable-ID equality and two-receipt consensus | `repository-owner-id-substitution` |
| Visibility changed | Signed visibility is not `public` | Hold the evidence; review why signing occurred under a different disclosure boundary | Exact signed visibility equality | `repository-visibility-flip` |
| Authority-context claim missing | Normalized receipt omits the evidence-backed result | Re-run the verified certificate normalizer; never infer the result from caller variables | Required boolean plus all underlying fields | `repository-owner-context-claim-missing` |
| Public-context claim missing | Receipt overstates or omits public-at-signing proof | Preserve the bundle and rerun with a supported verifier | Required boolean plus signed visibility | `public-repository-claim-missing` |

The new checkride covers 6 scenarios: 1 rehearsed and 5 fail-closed holds. The
universal matrix reaches **247 / 247**. Twenty related signals become at most one
probable-cause incident, a **95%** independent-alert reduction. The accepted shared
cooling proof remains unchanged: correlated cause at sample 19, first isolated
threshold at sample 46, for a 27-sample lead.

## Architecture and preserved evidence

- `gh attestation verify` remains the cryptographic verifier and emits its verified
  certificate summary.
- `truepanel.aegis.runner_attestation_consensus` is the replaceable TruePanel-owned
  policy boundary. It copies only non-secret claim values into normalized receipts.
- HoloDeck mutates one claim at a time and preserves a privacy-sanitized Black Box
  frame containing the correlated error set, not the certificate or OIDC token.
- Mission Control presents active incident, likely cause, supporting evidence,
  safest next action, verification state, and the unclosed deployment-subject and
  administration gaps on a mobile-safe details panel.
- CI regenerates the checkride, compares exact bytes, and uploads the two normalized
  receipts and deterministic result with the existing attestation artifact.

## Prior-Art Field Report

| Candidate | Actual code/docs inspected; capability | Maturity, fit, weight, security | License / provenance | Build vs adopt |
|---|---|---|---|---|
| [Fulcio OID registry](https://github.com/sigstore/fulcio/blob/main/docs/oid-info.md) and [certificate extensions](https://pkg.go.dev/github.com/sigstore/fulcio/pkg/certificate) | OIDs `.16`, `.17`, and `.22` bind owner URI, stable owner ID, and visibility; `.23` and `.24` describe deployment environment and raw OIDC subject | Authoritative, actively maintained, exact semantic fit. Provider formats remain provider-specific, so TruePanel uses exact GitHub expectations only | Apache-2.0; documentation/code inspected, not copied | **Adopt signed claim semantics behind the existing adapter.** |
| [GitHub CLI attestation verifier](https://cli.github.com/manual/gh_attestation_verify) | Current source commit `c74e78b8` and its verification policy/tests were inspected. The CLI verifies subject bytes, signer/source identity, repository/owner policy, timestamps, and emits JSON | Official and already installed on hosted runners. CI-only dependency. Offline bundles require stable repository IDs because names can be reused | MIT; invoked, not vendored | **Keep; add TruePanel post-verification policy.** |
| [`sigstore-go` v1.4.2](https://github.com/sigstore/sigstore-go/tree/v1.4.2/pkg/fulcio/certificate) | Actual `Extensions` code at commit `f1f5c2e6` exposes owner and visibility through `.22`; it does not yet parse `.23` or `.24` | Maintained and tested; directly explains the GitHub CLI JSON boundary and prevents fictional support claims | Apache-2.0; inspected, not copied | **Consume its output; fail closed on fields it cannot expose.** |
| [GitHub OIDC reference](https://docs.github.com/en/actions/reference/security/oidc) | PR, ref, environment, and post-2026 immutable owner/repository-ID subject formats | Official platform contract. Valuable future token-subject policy, but caller variables are not a substitute for signed certificate evidence | Documentation; hosted service | **Adapt exact subject rules only after the verifier exposes the signed claim.** |
| [SLSA Build requirements](https://slsa.dev/spec/v1.1/requirements) and [Provenance v1.2](https://slsa.dev/spec/v1.2/build-provenance) | Builder identity is the transitive trust boundary; higher levels require authentic provenance and build isolation | Mature portable model. It confirms that owner claims improve identity but do not create an independently governed builder | Community Specification License; concepts only | **Use vocabulary and trust limits; do not claim Build L3.** |
| [SPIRE](https://github.com/spiffe/spire) | Workload attestation, SPIFFE IDs, X.509/JWT SVIDs, mTLS and secret-store identity | CNCF graduated and strong for long-running service workloads; server/agent deployment and workload API are excessive for receipt-only CI | Apache-2.0; no code used | **Defer to future multi-service staging identity.** |
| [Sigstore policy-controller](https://github.com/sigstore/policy-controller) | Signature/attestation admission policy and fail-closed policy tests | Mature Kubernetes admission design, but TruePanel is not a Kubernetes admission controller and AEGIS must not gain deploy authority | Apache-2.0 | **Adapt policy/test separation; reject runtime integration.** |
| [OpenRCA benchmark](https://github.com/microsoft/OpenRCA) and [OpenRCA topology RCA](https://github.com/openrca/orca) | Multi-modal KPI/log/trace reasoning and topology-enriched probable causes | Useful evaluation and graph ideas; Docker/Kubernetes/LLM stacks add nondeterminism and attack surface to this six-case evidence gate | MIT and Apache-2.0 respectively; no code used | **Retain deterministic evidence-first correlation.** |
| [LitmusGo](https://github.com/litmuschaos/litmus-go) and [Chaos Mesh](https://github.com/chaos-mesh/chaos-mesh) | Pre/post checks, explicit chaos results, scheduled injection and recovery | Proven cloud-native patterns; cluster controllers are the wrong platform and could cross the no-actuation boundary | Apache-2.0; ideas only | **Adapt pre/post verification discipline in HoloDeck.** |
| [NAS Doctor](https://github.com/mcdays94/nas-doctor), [node_exporter](https://github.com/prometheus/node_exporter), [TrueNAS `py-SMART`](https://github.com/truenas/py-SMART) | SMART/ZFS/thermal trends, hardware sensors, standby-aware reads, host telemetry | Useful passive telemetry and root-cause patterns; none supplies signed recovery authority context. Direct adoption would duplicate existing collectors or introduce license/runtime weight | Upstream licenses vary (NAS Doctor repository license, Apache-2.0, LGPL-2.1); nothing copied | **Study passive semantics; no integration in this increment.** |
| `automatron` and generic executable runbooks | Automated monitoring-to-action path | Archived upstream or broad command authority conflicts with the hard no-actuation/no-deploy floor | Rejected regardless of license due maintenance and authority risk | **Reject.** |

### Incorporated shortcut and provenance

The only shortcut incorporated is the already-adopted MIT GitHub CLI verifier plus
the Apache-2.0 Fulcio/sigstore-go signed owner and visibility claims. TruePanel adds
original narrow policy and deterministic tests. No upstream source, schema, token,
certificate, credential, fixture, binary, or runtime package was copied or retained.

### Rejected and failed paths

- Parsing `.23`/`.24` from the current GitHub CLI JSON was rejected after inspecting
  its pinned `sigstore-go` v1.4.2 source: those fields do not exist in that summary.
- Reconstructing token subject from `GITHUB_EVENT_NAME`, owner, repository, or ref was
  rejected because caller-controlled context is not certificate evidence.
- Calling an empty deployment field proof of “no environment” was rejected because
  absence in an older parser is indistinguishable from absence in the certificate.
- Direct X.509 parsing, a second policy engine, SPIRE, or a Kubernetes admission
  controller would add maintenance/security weight without closing independent
  administration.
- Owner ID and public visibility are not represented as production authorization,
  independent administration, workflow protection, or trusted-builder isolation.

### Most promising collaboration opportunity

JT should approach the GitHub CLI artifact-attestations and Sigstore `sigstore-go` /
Fulcio maintainers about a versioned certificate-summary profile that exposes OIDs
`.23` and `.24` and documents upgrade compatibility. That would let TruePanel bind
the signed immutable OIDC subject and prove an explicitly empty deployment
environment without retaining bearer tokens or implementing X.509 parsing.

## Open risks and next gate

The caller and reusable builder remain in one repository and one administrative
domain. Mutable local workflow references and protection settings are not
cryptographically proven. Deployment environment and raw token subject remain
unverified. The strongest next step is still organizational, not algorithmic: move
the reviewed builder to a separately administered protected repository, pin its full
commit SHA, and rerun this exact owner/caller/signer/run policy before supervised
staging. No production deployment, trust promotion, live host access, service change,
hardware actuation, or storage/network/boot mutation occurred.
