# AEGIS Initiating Workflow Provenance · Prior-Art Field Report

Date: 2026-12-17  
Experiment: TP-EXP-0092  
Safety: deterministic HoloDeck and GitHub-hosted CI only; no deployment, host access,
hardware action, service mutation, credential retention, or production trust promotion.

## Outcome

AEGIS now binds the top-level workflow, its exact digest, triggering event, source ref,
workflow run, and attempt from the verified Fulcio certificate summary. These claims are
joined to the previously verified reusable-builder signer identity and to both exact
runner receipt subjects. A caller, ref, run, attempt, or trigger substitution becomes one
evidence-backed incident rather than a set of independent alerts.

The result is deliberately not called trusted-builder isolation. The calling workflow and
reusable workflow remain in the same pull-request-controlled repository, the local
workflow reference is mutable, branch protection is not independently verified, and no
separate administrator exists.

## Recovery Coverage Matrix increment

| Fault | Detection | Evidence-backed diagnosis | Safest recovery guidance | Machine verification | HoloDeck coverage |
|---|---|---|---|---|---|
| Initiating workflow substituted | `buildConfigURI` differs from the TruePanel CI workflow at the signed source ref | Certificate names another entrypoint | Hold; restore the reviewed caller and rerun | Exact URI/ref equality | `initiating-workflow-substitution` |
| Caller revision substituted | `buildConfigDigest` differs from source digest | Caller and source were not evaluated at the same revision | Hold; pin the reviewed revision and rerun | Digest equality | `initiating-workflow-digest-substitution` |
| Run or attempt replayed | `runInvocationURI` differs from run ID/attempt | Receipt belongs to another execution | Hold; obtain evidence from this run attempt | Exact invocation URI | `run-invocation-substitution` |
| Trigger missing | `buildTrigger` is empty | Invocation cause cannot be reconstructed | Hold; rerun with a complete Fulcio claim set | Non-empty trigger and cross-receipt consensus | `workflow-trigger-missing` |
| Source ref substituted | signed source ref disagrees with caller/signer URI suffixes | Workflow identity and source ref diverge | Hold; use one signed ref throughout | Exact three-way ref binding | `source-ref-substitution` |
| Invocation identity overstated | normalized receipt lacks the cryptographic claim | Policy tried to promote caller constants | Hold; re-verify the certificate-derived claims | Boolean claim plus all underlying fields | `invocation-identity-claim-missing` |

The combined matrix reaches **241 / 241** covered assertions across seven new scenarios.
Seventeen related signals compress to at most one incident (**94%** independent-alert
reduction). The retained shared-cooling proof still identifies the common cause at sample
19, before the first isolated threshold at sample 46: a 27-sample lead.

## Prior-art field report

| Candidate | What it supplies or teaches | Fit, maturity, security, dependency | License / notices | Recommendation |
|---|---|---|---|---|
| [GitHub artifact attestations](https://docs.github.com/en/actions/concepts/security/artifact-attestations) and [reusable-workflow SLSA guidance](https://docs.github.com/en/actions/how-tos/secure-your-work/use-artifact-attestations/increase-security-rating) | Official keyless provenance and reusable-builder model | Native platform fit, actively maintained, no long-lived key; same-repository administration is still not isolation | Documentation; hosted service | **Adopt behavior, keep the trust gap explicit.** |
| [GitHub CLI attestation verifier](https://github.com/cli/cli/tree/trunk/pkg/cmd/attestation) | Verified JSON certificate summary plus strict signer/source policies | Mature official CLI already present on hosted runners; CI-only dependency behind TruePanel normalization | MIT; invoked, not copied | **Adopt behind TruePanel interface.** |
| [Fulcio OID registry](https://github.com/sigstore/fulcio/blob/main/docs/oid-info.md) and [sigstore-go certificate parser](https://github.com/sigstore/sigstore-go/tree/main/pkg/fulcio/certificate) | Defines `buildConfigURI`, `buildConfigDigest`, `buildTrigger`, `runInvocationURI`, source ref, signer URI, and signer digest | Strongest shortcut: certificate extensions are signed claims, and the parser shows their stable JSON names | Fulcio Apache-2.0; sigstore-go Apache-2.0; inspected, not copied | **Adapt claim semantics; do not vendor parser code.** |
| [SLSA provenance](https://slsa.dev/spec/v1.0/provenance) | Separates builder identity, invocation, config source, materials, and completeness | Mature standard and portable vocabulary; implementation would be excessive when GitHub already emits compatible provenance | Community Specification License 1.0; older reference implementations Apache-2.0 | **Use architecture and vocabulary.** |
| [in-toto Attestation](https://github.com/in-toto/attestation) | Statement/subject/predicate envelope and interoperable predicate model | Mature ecosystem fit, already underlying GitHub attestations; no new runtime package needed | Apache-2.0 | **Use the model; no direct dependency.** |
| [OpenTelemetry events and trace links](https://opentelemetry.io/docs/specs/semconv/general/events/) | Correlation keys and compact structured event semantics | Strong architectural transfer for Black Box evidence; broad SDK dependency adds no value to deterministic verification | Apache-2.0 | **Adapt event-shape ideas only.** |
| [OpenRCA](https://github.com/microsoft/OpenRCA) | Benchmark/evaluation framing for root-cause analysis | Research value, but model weight and infrastructure mismatch a NAS control plane | MIT | **Study evaluation methods; reject runtime adoption.** |
| [Chaos Mesh](https://github.com/chaos-mesh/chaos-mesh) / [LitmusChaos](https://github.com/litmuschaos/litmus) | Fault-injection taxonomies and experiment lifecycles | Mature Kubernetes tools, too heavy and unsafe for direct NAS/hardware use; HoloDeck retains deterministic fixtures instead | Apache-2.0 | **Borrow taxonomy; reject deployment.** |
| [smartmontools](https://github.com/smartmontools/smartmontools), [node_exporter](https://github.com/prometheus/node_exporter), and [TrueNAS API docs](https://www.truenas.com/docs/api/) | Storage/host telemetry sources and established metric semantics | Useful passive adapters; none supplies evidence-governed recovery or caller provenance | GPL-2.0-or-later, Apache-2.0, vendor docs respectively | **Keep as passive-source candidates, not copied code.** |

QNAP utilities and general homelab dashboards were also reviewed as telemetry/UI prior art.
They do not provide cryptographically joined workflow/run provenance, deterministic
recovery verification, or a compatible shortcut stronger than the existing adapters.

## Adopted shortcut and provenance

No third-party source was copied, vendored, or modified. The implementation invokes the
existing MIT-licensed GitHub CLI verifier, then extends the TruePanel-owned normalization
boundary to consume certificate fields documented by Apache-2.0 Fulcio and parsed by
Apache-2.0 sigstore-go. No runtime dependency or notice file is added because no code is
distributed. Existing pinned `actions/attest` provenance remains unchanged.

## Rejected paths

The following candidates and shortcuts were rejected after inspection:

- Trusting workflow/run values supplied by the caller: circular and forgeable.
- Parsing an unverified OIDC token or retaining token bytes: unnecessary credential risk.
- Treating a run ID alone as provenance: replay and attempt ambiguity remain.
- Claiming SLSA Build Level 3 from a same-repository local reference: administration and
  protection boundaries are unproven.
- Adding a general anomaly-detection, chaos, or observability platform: large dependency
  and attack surface for no improvement to this certificate-verification boundary.
- Copying certificate parser code: avoidable provenance and maintenance burden.

## Failed paths and open risks

The previous receipt normalized signer identity but did not preserve initiating workflow,
trigger, or invocation URI, so two valid-looking receipts could not prove they came from
the same caller/run attempt using only certificate evidence. This increment closes that
gap. It cannot close the organizational boundary: branch rules, independent maintenance,
separate administration, hardware-backed custody, staging, and production authority
remain zero or false.

The GitHub CLI JSON summary is an external interface. Schema drift is fail-closed because
missing fields reject normalization; pinning and compatibility monitoring remain useful
future hardening.

## Collaboration opportunity

The most valuable conversation for JT is with the GitHub CLI artifact-attestations team
and Sigstore Fulcio maintainers about a documented, versioned certificate-summary schema.
That would reduce downstream parser risk for every verifier consuming these signed
workflow and invocation claims.

## Strongest next step

Move the reviewed reusable builder to a separately administered protected repository,
pin the call by full commit SHA, and rerun this exact caller/signer/run claim verifier.
Until that authority boundary exists, AEGIS must continue to report readiness only.
