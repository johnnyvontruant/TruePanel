# AEGIS Cross-Runner Quorum Consensus

This increment closes the single-runner custody boundary left by the
implementation-diverse 3-of-5 policy-root verifier. Python/OpenSSL now verifies
the exact public bundle in a fresh GitHub-hosted Linux job while the Go
standard-library oracle verifies it in a fresh GitHub-hosted macOS job. Each
emits a TruePanel-owned execution receipt that binds the verifier verdict to the
receipt digest, complete public-bundle digest, workflow run and attempt, source
revision, job identity, and runner operating system. A third job receives only
the four public receipts and fails closed on any disagreement.

This is stronger process and platform isolation, not organizational
independence. Both jobs remain controlled by one repository and GitHub trust
domain. The execution claims are not artifact attestations, the five signing
keys remain ephemeral software fixtures, separately operated verifier
organizations and custodians remain zero, and no receipt grants publication,
deployment, runtime, storage, network, production-trust, or hardware authority.

## Architecture and CI contract

The existing HoloDeck job remains the sole generator of the public ceremony.
The two verifier jobs independently download that artifact and the predecessor
rotation receipt. The Linux job re-runs the Python verifier; the macOS job runs
the Go tests and oracle. Neither runner receipt contains a token, credential, or
private key. The final consensus job does not download the ceremony bundle and
therefore cannot silently re-evaluate or repair either result.

The deterministic bundle digest length-prefixes every relative path and file
body, rejects symlinks, and is independent of filesystem enumeration order. The
runner receipt deliberately records `artifact_attested=false` and
`separately_operated=false`; those are visible commissioning gaps, not implied
properties. A new actionable quorum change cannot pass CI without recovery
guidance, machine-verifiable criteria, deterministic mutations, two isolated
verdicts, and exact cross-runner agreement.

## Recovery Coverage Matrix

| Fault | Detection | Evidence-backed diagnosis | Safest recovery guidance | Machine-verifiable resolution | HoloDeck regression |
|---|---|---|---|---|---|
| Valid cross-runner consensus | All four receipts agree | Linux Python and macOS Go jobs evaluated identical public bytes | Preserve receipts; grant no operational authority | Cross-runner status is rehearsed | `linux-macos-runner-consensus` |
| Implementation consensus hold | Inner consensus status is not rehearsed | A verifier rejected or disagreed on the ceremony | Quarantine all receipts and retain root v1 | Both raw verifier receipts pass unchanged input | `implementation-consensus-held` |
| Python receipt substitution | Python receipt digest differs | Runner envelope and consumed verdict are not the same object | Restore the exact uploaded receipt | Canonical SHA-256 matches | `python-receipt-digest-mismatch` |
| Go receipt substitution | Go receipt digest differs | Runner envelope and consumed verdict are not the same object | Restore the exact uploaded receipt | Canonical SHA-256 matches | `go-receipt-digest-mismatch` |
| One job impersonates both roles | Job identities are equal or invalid | Results lack separate execution boundaries | Re-run the named Python and Go jobs | Two reviewed job IDs appear | `runner-job-not-distinct` |
| One platform supplies both results | Runner OS identities are equal or invalid | Platform-diverse path was not exercised | Re-run Linux and macOS jobs | Two reviewed OS identities appear | `runner-os-not-distinct` |
| Workflow run mismatch | Run IDs differ | Receipts came from different workflow executions | Discard both and repeat one workflow | Exact run ID agreement | `workflow-run-mismatch` |
| Workflow attempt mismatch | Attempt IDs differ | A retry result was mixed with an older attempt | Discard stale artifacts | Exact attempt agreement | `workflow-attempt-mismatch` |
| Source revision mismatch | Commit SHAs differ | Verifiers executed different code | Repeat both at one reviewed commit | Exact source SHA agreement | `source-revision-mismatch` |
| Public-bundle mismatch | Bundle digests differ | Verifiers saw different names or bytes | Quarantine and re-export once | Exact bundle SHA-256 agreement | `public-bundle-mismatch` |
| Python role mismatch | Role or implementation differs | Linux receipt is not from the reviewed Python path | Re-run the pinned job | Exact role, OS and implementation | `python-runner-role-invalid` |
| Go role mismatch | Role or implementation differs | macOS receipt is not from the reviewed Go path | Re-run the pinned job | Exact role, OS and implementation | `go-runner-role-invalid` |
| Hosted runner unproven | Hosted claim is not true | Execution isolation claim is incomplete | Use a reviewed hosted job | Hosted claim restored | `hosted-runner-unproven` |
| Fresh runner unproven | Fresh-runner claim is not true | Prior-state contamination cannot be excluded | Provision a fresh runner | Fresh claim restored | `fresh-runner-unproven` |
| Unsupported operator claim | Either job claims separate operation | One repository operator was mislabeled as independent | Restore explicit false and preserve gap | Both claims remain false | `operator-claim-unsupported` |
| Secret consumption | Receipt reports secret use | Verification gained unnecessary ambient authority | Remove secrets and re-run public inputs | Both report no secrets | `secret-consumption-detected` |
| Verifier network call | Receipt reports a verifier network call | Verification is no longer input-bounded | Re-run offline from downloaded bytes | Both report zero calls | `go-verifier-network-call` |
| Authority escalation | Any receipt claims trust or deployment authority | Verification was confused with authorization | Revoke receipt and restore denials | All authority fields remain false | `runner-authority-escalation` |
| Missing artifact attestation | Explicit metric remains zero | Job claims are digest-bound but not signed provenance | Keep result non-production; add reviewed attestation later | Future signed provenance verifies | commissioning gap, not accepted as trust |

The accepted matrix is 196/196. Twenty sanitized Black Box frames preserve one
pass and nineteen fail-closed counterexamples. Eleven related signals
correlate to at most one incident, a 91% reduction from independent alerting.
The retained cooling proof still identifies the shared cause at sample 19 versus
isolated thresholds at sample 46, a 27-sample lead.

## Prior-Art Field Report

Research and source inspection were refreshed on 2026-12-13.

| Candidate | Actual material inspected | Capability or lesson | Fit, maturity, dependency, and security | License / provenance | Recommendation |
|---|---|---|---|---|---|
| [GitHub Actions jobs and runners](https://docs.github.com/en/actions/get-started/understand-github-actions) | Official job, dependency, matrix and fresh-runner documentation | Jobs provide fresh VM boundaries and explicit artifact handoff | Native platform fit and zero runtime dependency; same repository is still one operator domain | Service documentation; workflow syntax original; no code copied | **Adopt separate jobs, not an independence claim.** |
| [GitHub artifact attestations](https://docs.github.com/en/actions/concepts/security/artifact-attestations) | Sigstore-backed attestation and reusable-workflow isolation guidance | Future cryptographic binding of outputs to workflow identity | Mature, but adds OIDC/attestation permissions and network service authority beyond this bounded increment | GitHub service built on Sigstore; no action incorporated | **Next provenance gate after permission review.** |
| [SLSA build requirements](https://slsa.dev/spec/v1.0/requirements) | Hosted, isolated and provenance requirements | Ephemeral isolation is distinct from producer or operator independence | Mature open standard; exact vocabulary fit, not a verifier for this ceremony | Community specification; Apache-2.0 repository; no code copied | **Adopt the isolation vocabulary.** |
| [in-toto layouts](https://in-toto.io/docs/getting-started/) | Functionary, material, product and inspection rules | Named steps should bind inputs and outputs rather than exchange informal status | Mature CNCF project; full signed layout is unnecessary weight here | Apache-2.0; no schema or code copied | **Adapt digest-bound step receipts.** |
| [Sigstore root-signing](https://github.com/sigstore/root-signing) | Keyholder, staging, client-test and publication workflow | Real independence requires named people, personal hardware keys and staged clients | Actively operated model; far beyond fixture custody and intentionally not embedded | Apache-2.0; no workflow copied | **Operational commissioning model.** |
| [TUF specification](https://theupdateframework.github.io/specification/latest/) | Threshold, root continuity and compromise-resilience model | Cross-runner isolation does not replace threshold key custody | CNCF Graduated; already supplies ceremony invariants | Specification with MIT/Apache-2.0 implementations; no code copied | **Retain the existing 3-of-5 policy.** |

### Build versus adopt and provenance

The legitimate shortcut was GitHub Actions' documented fresh per-job runner
boundary combined with SLSA's precise distinction between hosted and isolated
execution. TruePanel implemented original receipt generation and consensus code
using only the Python standard library behind a TruePanel-owned interface. No
third-party code, schema, binary, service integration, fixture, or dependency
was incorporated, so there is no third-party notice to add and the adapter
remains replaceable.

### Rejected and failed paths

- Calling two jobs independent operators was rejected; one repository and
  account remain one administrative trust domain.
- Passing the original bundle to the final consensus job was rejected; that job
  may compare receipts but must not silently substitute its own verdict.
- Treating job names or OS labels alone as proof was rejected; exact receipt,
  source, run, attempt and public-bundle digests must also agree.
- Reusing one job with sequential Python and Go steps was rejected because one
  process boundary could influence both results.
- Enabling artifact-attestation write and OIDC permissions without a separate
  permission and threat-model review was rejected.
- Using self-hosted runners was rejected because persistence and ambient secrets
  would weaken the bounded fresh-runner claim.
- Network verification, automatic publication and runtime embedding were
  rejected because they add authority rather than verification evidence.

### Collaboration opportunity

GitHub Actions artifact-attestation maintainers are the strongest collaboration
target for reviewing a future least-privilege provenance gate. Sigstore
root-signing maintainers are the strongest target for the later human and
hardware custody ceremony. JT could approach both with these sanitized public
receipts; nobody was contacted.

## Safety and strongest next step

No live host, service, storage, network endpoint, credential, or hardware path
is used. No deployment, publication, mutation, or trust promotion occurs. The
strongest next step is a reviewed GitHub artifact-attestation gate with minimum
permissions, followed by execution of these exact interfaces in separately
administered organizations. Only after that should five reviewed identities use
independently held hardware-backed keys in a supervised staging-only ceremony.
