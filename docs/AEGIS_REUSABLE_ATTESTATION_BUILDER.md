# AEGIS Reusable Attestation Builder

## Outcome

AEGIS now moves the complete Linux/Python and macOS/Go receipt-production,
verification, keyless signing, strict verification, and consensus path behind
one reusable GitHub Actions workflow. The caller grants only `contents: read`,
`id-token: write`, and `attestations: write`; the called workflow narrows the
write permissions to its two signing jobs. The consensus job has read-only
repository access.

The new boundary is deliberately **readiness only**. A same-repository local
reference is changed by the same pull request as its caller, so it is neither
an immutable external reference nor a separately protected builder. The receipt
therefore reports `trusted_builder_isolation: false`, preserves four explicit
coverage gaps, and grants no deployment or production authority.

## Architecture and CI contract

`.github/workflows/aegis-attested-quorum-builder.yml` is called as one job from
the main CI graph after the public quorum and rotation artifacts exist. It:

1. independently produces the Python/OpenSSL receipt on Linux;
2. independently produces the Go-standard-library receipt on macOS;
3. attests each exact receipt with the pinned `actions/attest` commit;
4. verifies both bundles against the reusable workflow path, repository,
   source revision, predicate, OIDC issuer, timestamps, and hosted-runner rule;
5. reaches cross-runner and signed-subject consensus; and
6. emits a reusable-builder readiness receipt and HoloDeck evidence.

`reusable_builder_boundary` is the TruePanel-owned policy adapter. It separates
"the reusable workflow identity was verified" from "the workflow is a trusted
builder." Trust requires an external repository, immutable reference, protected
workflow, separate administration, and an otherwise clean receipt. The local
workflow may rehearse successfully while trust promotion remains false.

## HoloDeck and Black Box proof

Eight deterministic scenarios exercise the boundary:

- current same-repository reusable boundary: `REHEARSED`, readiness only;
- predecessor attestation consensus held: `HOLD`;
- signer workflow substitution: `HOLD`;
- builder workflow SHA substitution: `HOLD`;
- source revision substitution: `HOLD`;
- authority escalation: `HOLD`;
- protected external builder model: `REHEARSED`, isolation modeled; and
- same-repository workflow with every other flag true: `REHEARSED`, but never
  trusted-builder isolated.

Measurements remain safety-bound: 226/226 recovery contracts covered, 13
related signals correlated into at most one incident, 92% independent-alert
reduction, shared-cooling cause at sample 19 versus isolated threshold at 46
(27-sample lead), zero unsafe recoveries, deployments, hardware actions, or
production trust promotions. Every scenario preserves a sanitized Black Box
frame and no OIDC token or signing credential.

## Prior-Art Field Report

Research was refreshed on 2026-12-15 and included the actual documentation,
workflow metadata, license files, and implementation contracts rather than
repository descriptions alone.

| Candidate | What was inspected and supplied | Maturity / fit / security | License and provenance | Decision |
|---|---|---|---|---|
| [GitHub reusable workflows](https://docs.github.com/en/actions/how-tos/reuse-automations/reuse-workflows) | Called-workflow syntax, job-level use, outputs, permission behavior, and cross-repository reference forms | Native, maintained, zero runtime weight. It can contain the whole multi-job builder. A local path cannot be pinned independently of the caller. | Platform feature; no code copied. | **Adopt the interface now; require an external commit-SHA reference for later trust.** |
| [GitHub OIDC reference](https://docs.github.com/en/actions/reference/security/oidc) | `job_workflow_ref`, `job_workflow_sha`, repository identity claims, and reusable-workflow subject-policy examples | Official and actively maintained. These claims are the right future authorization boundary, but an OIDC token must remain ephemeral and must not be stored as evidence. | Documentation; no code copied. | **Adopt claim vocabulary and signer policy; never retain tokens.** |
| [`actions/attest`](https://github.com/actions/attest) | `action.yml`, README, bundle output, permission contract, subject path handling, Node 24 runtime, and pinned v4.2.2 source revision | Official, tested, maintained, small CI-only integration. It creates SLSA provenance and a portable Sigstore bundle. Exact subject paths avoid ambiguous discovery. | MIT; immutable commit and upstream link retained. No source copied or vendored. | **Keep pinned behind TruePanel's adapter.** |
| [GitHub artifact attestation guide](https://docs.github.com/en/actions/how-tos/secure-your-work/use-artifact-attestations/use-artifact-attestations) | Required `id-token`, `contents`, and `attestations` permissions plus verification guidance | Direct platform fit. An attestation establishes provenance, not safety, operator independence, or a protected builder by itself. | Documentation; no code copied. | **Adopt least privilege and exact-byte verification only.** |
| [SLSA levels and provenance](https://slsa.dev/spec/v1.2/levels) | Build provenance, hosted build platform, isolated build and trusted-builder distinctions | Mature cross-ecosystem model. Full Build L3 trust depends on the builder's governance and isolation, not merely emitting a predicate. | Specification repository Apache-2.0; no code copied. | **Adopt semantics; keep the current trust gap explicit.** |
| [in-toto attestation](https://github.com/in-toto/attestation) | Signed statement subject/predicate model and license | Mature CNCF supply-chain format and already used by the GitHub action. Adding a separate runtime implementation would duplicate maintained behavior. | Apache-2.0; generated statements consumed, no implementation copied. | **Use the format; do not add a runtime dependency.** |
| [Sigstore root-signing](https://github.com/sigstore/root-signing) | Staged ceremonies, keyholder roles, test clients, publication and custody practices | Strong operational precedent for real human custody, but not a software shortcut that can legitimately simulate independent administration. | Apache-2.0; no code or workflow copied. | **Future collaboration and ceremony model.** |

### Build versus adopt and incorporated shortcut

The incorporated shortcut is GitHub's reusable workflow plus the already-pinned
MIT attestation action. TruePanel does not implement X.509, Sigstore, DSSE, or
SLSA signing. It owns only the fail-closed policy, normalized receipt,
deterministic simulation, recovery guidance, UI, and tests, so the third-party
behavior can be replaced later. There is no new appliance runtime dependency.

### Rejected and failed paths

- Treating a same-repository local call as protected was rejected because the
  pull request controls caller and called workflow together.
- A branch or tag reference for a future external builder was rejected; GitHub
  explicitly recommends a commit SHA when immutability matters.
- Persisting an OIDC token to prove `job_workflow_ref` was rejected as needless
  credential exposure. Signed certificate policy and GitHub CLI verification
  remain the evidence boundary.
- Granting OIDC and attestation writes to the whole workflow was rejected; the
  consensus job remains read-only.
- A composite action was rejected because it cannot own multiple jobs or
  runner selection and would retain the caller workflow as the signer identity.
- `slsa-github-generator` was not adopted: it would add another generator and
  migration surface while GitHub's native attestation action already emits the
  required predicate. Its architecture remains useful inspiration.
- OPA, Cosign scripting, custom Fulcio/Rekor clients, and production-side
  verification were rejected as unnecessary dependency and security weight.

### Most promising collaboration opportunity

JT should approach the GitHub `actions/attest` and GitHub CLI maintainers for a
review of signer-workflow policy over a cross-repository, commit-pinned reusable
builder. The most useful question is how to preserve and verify
`job_workflow_ref` / `job_workflow_sha` evidence without retaining an OIDC token.
For the later human ceremony, Sigstore root-signing maintainers remain the best
operational-custody reference. Nobody was contacted and nothing was posted.

## Safety, remaining gaps, and next gate

No live host, NAS, service, fan, LCD, LED, pool, disk, network, boot task, or
credential was touched. The builder has no deployment step or production
authority. Its four active gaps are same-repository caller control, missing
immutable external reference, unverified workflow protection, and absent
independent administration.

The strongest next step is to place the reviewed reusable workflow in a
separately administered repository, protect its maintenance path, call it by
full commit SHA, and verify its exact `job_workflow_ref` and `job_workflow_sha`.
Only after that external run succeeds should AEGIS consider a supervised,
hardware-backed staging ceremony; production deployment remains a separate
explicit gate.

## Reproduction

```bash
python -m truepanel.holodeck.aegis_reusable_builder_boundary \
  --output /tmp/aegis-reusable-builder-boundary-checkride-v1.json
diff -u docs/evidence/aegis-reusable-builder-boundary-checkride-v1.json \
  /tmp/aegis-reusable-builder-boundary-checkride-v1.json
pytest -q tests/test_aegis_reusable_builder_boundary.py \
  tests/test_aegis_attested_runner_consensus.py \
  tests/test_aegis_cross_runner_quorum_consensus.py
python -m truepanel.hangar validate --root .
node --check truepanel/web/static/reliability-view.js
```
