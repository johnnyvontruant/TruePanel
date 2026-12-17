# AEGIS Cryptographic Workflow Claims

## Morning result

This follow-up closes a provenance ambiguity in the reusable attestation builder.
The verifier now requires GitHub CLI's `--signer-digest` policy and the
TruePanel-owned normalizer independently reads the verified Fulcio certificate
summary. It binds the signer workflow URI and commit, certificate SAN, source
repository URI and immutable identifier, source commit, and hosted-runner claim
to both signed runner receipts. Caller-supplied workflow metadata can no longer
stand in for those certificate claims.

In GitHub OIDC vocabulary these are the signed certificate counterparts of
`job_workflow_ref` / `job_workflow_sha`: `buildSignerURI`,
`buildSignerDigest`, and `sourceRepositoryIdentifier`.

This is a simulation/readiness result only. The workflow is still stored in the
same repository and controlled by the same pull request. It is not separately
administered or independently protected, and no production trust, deployment,
credential, storage, network, service, or hardware authority is granted.

## Architecture and evidence flow

1. Linux/Python and macOS/Go jobs produce exact compact runner receipts.
2. Each receipt is signed by the pinned `actions/attest` action and retained
   with its portable Sigstore bundle.
3. `gh attestation verify` enforces the repository, reusable workflow path,
   exact signer digest, exact source digest, SLSA predicate, OIDC issuer, and
   hosted-runner policy.
4. `runner_attestation_consensus` consumes only the verified certificate summary
   and verified timestamp fields for identity decisions. It rejects signer URI,
   SAN, signer digest, source URI/ID/digest, or runner-environment substitution.
5. `reusable_builder_boundary` requires both runner attestations to agree and
   makes the certificate-derived workflow digest a prerequisite for readiness.
6. HoloDeck preserves 28 attestation scenarios and 10 builder-boundary scenarios;
   sanitized Black Box frames retain verdicts and errors, never an OIDC token or
   private signing material.

## Recovery Coverage Matrix progress

| Fault | Detection and evidence | Diagnosis | Safest action | Verification | HoloDeck |
| --- | --- | --- | --- | --- | --- |
| Signer workflow substitution | Certificate `buildSignerURI` and SAN | Wrong reusable workflow signed the receipt | Quarantine both receipt/bundle pairs | Exact URI prefix and SAN equality | Hold |
| Workflow revision substitution | Certificate `buildSignerDigest`; CLI `--signer-digest` | Expected workflow path ran at an unexpected commit | Preserve verification JSON and rerun pinned workflow | Digest equals the source revision for the local builder | Hold |
| Source repository substitution | Certificate URI and immutable repository ID | Provenance belongs to another repository | Reject without fallback | URI and repository ID both match | Hold |
| Source revision substitution | Certificate `sourceRepositoryDigest`; CLI `--source-digest` | Correct repository, wrong source commit | Rebuild from reviewed revision | Certificate and consensus source SHA agree | Hold |
| Self-hosted execution | Certificate `runnerEnvironment`; CLI deny policy | Runner isolation policy not met | Rerun on hosted runner | `github-hosted` required | Hold |
| Valid current boundary | All certificate claims, two subjects, two bundles, timestamps | Workflow identity is cryptographically bound but not independently controlled | Keep readiness-only; migrate builder before promotion | 234/234 matrix entries covered | Rehearsed |

The established multi-signal cooling proof remains intact: shared cooling is
identified at sample 19 versus isolated thresholds at sample 46, a 27-sample
lead, with 13 related signals collapsed into at most one incident (92% alert
reduction). This increment does not recalibrate those thermal measurements.

## Prior-Art Field Report

| Candidate | What the code/docs supply | Fit, maintenance, security, dependency | License / attribution | Recommendation |
| --- | --- | --- | --- | --- |
| [GitHub CLI attestation verifier](https://github.com/cli/cli/tree/trunk/pkg/cmd/attestation) | Official verifier, strict `--signer-digest` and `--source-digest` policies, parsed certificate JSON | Best platform fit; actively maintained and already present in CI. Its source confirms `signature.certificate` and verified timestamps are the non-workflow-controlled policy inputs. No runtime dependency. | MIT; invoked, not copied | **Adopt the flags and JSON contract behind TruePanel's adapter.** |
| [sigstore-go certificate parser](https://github.com/sigstore/sigstore-go/tree/main/pkg/fulcio/certificate) | Canonical Fulcio OID-to-JSON mapping for signer URI/digest, runner environment, source repository identity/digest/ref | Mature Sigstore implementation used transitively by GitHub CLI. Direct embedding would add unnecessary Go/runtime weight; inspecting it removed field-name guesswork. | Apache-2.0; no code copied | **Adapt its published field vocabulary; do not vendor.** |
| [Fulcio OIDC certificate extensions](https://github.com/sigstore/fulcio/blob/main/docs/oid-info.md) | Explains how identity-token claims become signed X.509 extensions | Strong architectural basis for preserving identity without retaining bearer tokens. Platform trust still does not prove separate administration. | Apache-2.0; documentation only | **Adopt the identity boundary.** |
| [GitHub artifact attestation verification](https://docs.github.com/en/actions/how-tos/secure-your-work/use-artifact-attestations/verify-attestations) | Official verification and reusable-workflow guidance | Lowest operational weight and native GitHub fit. Attestation is provenance, not automatic recovery or production trust. | Documentation | **Adopt for CI; keep TruePanel policy separate.** |
| [GitHub reusable-workflow SLSA guidance](https://docs.github.com/en/actions/how-tos/secure-your-work/use-artifact-attestations/increase-security-rating) | Protected reusable builder model and immutable-reference direction | The target architecture for the next administrative step. Cannot be truthfully simulated into existence inside this repository. | Documentation | **Adopt after a separately administered repository exists.** |
| [in-toto attestation](https://github.com/in-toto/attestation) | Subject/predicate separation and portable provenance model | Mature CNCF format already emitted by the chosen action; a second implementation would duplicate maintained code. | Apache-2.0; generated statements consumed | **Use the format; do not add a library.** |
| [SLSA provenance](https://slsa.dev/spec/v1.2/provenance) | Builder/source identity and verifier expectations | Useful assurance vocabulary. SLSA levels must not be claimed before isolation requirements exist. | CC-BY-4.0 specification | **Use as architecture, not a marketing claim.** |
| [OpenTelemetry semantic conventions](https://opentelemetry.io/docs/specs/semconv/) and [OpenRCA](https://github.com/fishbigger/OpenRCA) | Portable signal naming and graph/RCA research | Valuable future correlation inputs, but dependency and model complexity are disproportionate to this deterministic rule set. | Apache-2.0 for OTel; candidate-specific review required | **Borrow concepts; defer code adoption.** |
| [Chaos Mesh](https://github.com/chaos-mesh/chaos-mesh) and [LitmusChaos](https://github.com/litmuschaos/litmus) | Deterministic fault-injection patterns and experiment lifecycles | Mature for Kubernetes, too heavy and unsafe for direct NAS-host integration. HoloDeck provides the needed deterministic seam without cluster privileges. | Apache-2.0 | **Architectural inspiration only.** |
| [smartmontools](https://github.com/smartmontools/smartmontools) and [Prometheus node_exporter](https://github.com/prometheus/node_exporter) | Battle-tested SMART and host telemetry collection | Valuable passive inputs, but neither supplies TruePanel's recovery/verification contract. Existing platform collectors should remain wrapped and read-only. | GPL-2.0-or-later / Apache-2.0 | **Integrate through interfaces only; copy no GPL code.** |

### Rejected shortcuts

- Parsing the raw certificate or implementing X.509/OID handling in Python was
  rejected: GitHub CLI already performs cryptographic verification and emits a
  stable policy-oriented summary.
- Trusting `statement.predicate` workflow fields was rejected because the
  originating workflow can control them.
- Saving the OIDC bearer token was rejected as credential retention with no
  verification advantage.
- Treating two attestations as two independent operators or job identities was
  rejected; both certificates identify the same workflow trust domain.
- Vendoring Sigstore or adding a production policy engine was rejected as
  unnecessary dependency and replacement cost.
- Kubernetes chaos frameworks and autonomous remediation engines were rejected
  for direct host use because they require privileges and expand the safety
  boundary beyond passive deterministic simulation.

No third-party source was copied or modified. The incorporated shortcut is the
existing GitHub CLI verifier plus its certificate-summary contract, wrapped by
TruePanel-owned normalization and substitution tests. The CLI is MIT-licensed;
sigstore-go and the referenced attestation formats are Apache-2.0. Existing
repository notices remain sufficient because these tools are invoked or their
documented interfaces consumed, not redistributed.

The strongest collaboration opportunity is with GitHub CLI's attestation
maintainers: a documented, versioned verification-result JSON schema would make
policy adapters safer across releases. JT could also ask GitHub Actions artifact
attestation maintainers about a reference protected-builder repository pattern
for small self-hosted infrastructure projects. No maintainer was contacted.

## Failed paths and open risks

- Local tests initially found no `pytest` in the default runtime; the repository's
  established isolated development environment was used without changing the
  host or repository dependencies.
- The first installed-wheel smoke exposed its intentionally exact HANGAR entry
  count as stale after TP-EXP-0091 was added. The packaged contract was advanced
  from 89 to 90 entries, then the fresh-wheel smoke passed.
- Repository-wide Ruff reports 548 pre-existing findings outside this increment;
  targeted Ruff checks for every changed Python file pass. No unrelated cleanup
  was folded into this branch.
- The managed execution sandbox denies AF_UNIX socket creation; five unrelated
  round-trip tests were explicitly deselected for the local full run. Hosted CI
  remains the authoritative execution of those tests.
- The new cryptographic workflow identity does not close same-repository caller
  control, immutable external-reference, protected maintenance, or independent
  administration gaps.
- GitHub CLI's JSON representation is an external interface. Tests pin the fields
  TruePanel consumes, but a future CLI schema change must fail closed and be
  reviewed.
- Hosted runners and GitHub's identity/control plane remain common-mode trust.
- No live NAS evidence, credentials, services, storage, fans, LCD, LEDs, network,
  boot tasks, or deployment paths were touched.

## Reproduction

```bash
python -m truepanel.holodeck.aegis_attested_runner_consensus \
  --output /tmp/aegis-cryptographic-runner-attestation-checkride-v1.json
python -m truepanel.holodeck.aegis_reusable_builder_boundary \
  --output /tmp/aegis-cryptographic-workflow-claims-checkride-v1.json
pytest -q tests/test_aegis_attested_runner_consensus.py \
  tests/test_aegis_reusable_builder_boundary.py
python -m truepanel.hangar validate --root .
node --check truepanel/web/static/reliability-view.js
```

## Deploy / no-deploy

**NO DEPLOY.** This branch is review-only. The strongest next step is to move
the reviewed reusable workflow into a separately administered protected
repository, pin the caller to its full commit SHA, and run this exact
certificate-claim verifier before any supervised hardware-backed staging gate.
