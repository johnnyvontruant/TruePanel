# AEGIS Attested Runner Consensus

This increment closes the unsigned-artifact gap after the Linux Python and
macOS Go quorum verifiers. Each producer job now signs the exact compact JSON
runner receipt as an in-toto subject with GitHub's Sigstore-backed artifact
attestation service. The terminal job verifies both saved bundles against the
actual subject bytes, repository, signer workflow, source revision, SLSA
predicate, GitHub Actions OIDC issuer, hosted-runner policy, and transparency
timestamp before TruePanel's consensus policy accepts the pair.

It does **not** make the two jobs independent custodians. Both certificates
name the same repository workflow; GitHub's certificate does not give the jobs
separate administrative identities. Predicate fields are workflow-controlled,
there is no protected reusable builder, separately operated verifier
organizations remain zero, and the five ceremony keys remain software
fixtures. No attestation grants publication, deployment, runtime, storage,
network, production-trust, or hardware authority.

## Architecture and CI contract

Only the two receipt-producing jobs receive job-scoped `id-token: write` and
`attestations: write`; every unspecified token permission becomes `none` and
`contents` remains read-only. `actions/attest` is pinned to immutable v4.2.2
commit `1e69f48acb82d1966a394da916b4c1698aa569d6`, storage-record creation and
summary publication are disabled, and no long-lived signing key or repository
secret is used. The generated Sigstore bundles travel beside the public
receipts through the existing same-run artifact boundary.

The final job uses GitHub CLI's verifier with an on-disk bundle and strict
`--repo`, `--signer-workflow`, `--source-digest`, `--predicate-type`,
`--cert-oidc-issuer`, and `--deny-self-hosted-runners` policy. A TruePanel-owned
adapter independently hashes the subject bytes, requires exactly one matching
SLSA statement and at least one verified timestamp, normalizes only the bounded
evidence, and then evaluates both attestations together with the prior
cross-runner receipt. Certificates and OIDC tokens are not copied into Black
Box frames; replaceable public bundles and normalized verification receipts are
preserved.

## Recovery Coverage Matrix

| Fault | Detection | Evidence-backed diagnosis | Safest recovery guidance | Machine-verifiable resolution | HoloDeck regression |
|---|---|---|---|---|---|
| Valid attested consensus | Both exact subjects pass strict GitHub CLI and TruePanel policy | Same workflow and source produced both verified receipt bytes | Preserve bundles and receipts; grant no operational authority | Two distinct bundles, two exact subjects, two timestamps | `two-sigstore-bundles-verified` |
| Predecessor consensus held | Cross-runner status is not rehearsed | Signing cannot repair a rejected verifier result | Quarantine the full set and retain root v1 | Prior cross-runner receipt passes unchanged | `cross-runner-consensus-held` |
| Attestation absent or held | Normalized status is not verified | One receipt lacks signed provenance | Reject both; rerun both producer jobs | Both statuses are verified | `python-attestation-status-held`, `go-attestation-status-held` |
| Subject substitution | Verified digest differs from exact receipt bytes | Bundle covers another file | Preserve counterexample and regenerate from exact output | Local SHA-256 equals in-toto subject | `python-subject-substitution`, `go-subject-substitution` |
| Repository substitution | Name or immutable repository ID differs | Similar names cannot establish provenance | Reject and verify against reviewed repository identity | Name and ID both match | `repository-name-substitution`, `repository-id-substitution` |
| Source/run drift | Revision, run or attempt differs | Results were mixed across executions or retries | Discard stale artifacts and repeat once | Exact source, run and attempt agreement | `source-revision-substitution`, `workflow-run-substitution`, `workflow-attempt-substitution` |
| Predicate or issuer substitution | SLSA v1 or Actions OIDC identity differs | Claim is outside the reviewed trust path | Reject; do not relax policy flags | Exact predicate and issuer pass | `predicate-type-substitution`, `oidc-issuer-substitution` |
| Transparency evidence absent | Verified timestamp count is zero | Signature lacks the reviewed public witness evidence | Hold and preserve the failed bundle | At least one verified timestamp per subject | `transparency-timestamp-missing` |
| Signer or runner policy mismatch | Workflow, job binding, strict-policy, or hosted policy differs | Unreviewed workflow or execution class produced evidence | Rerun the pinned hosted jobs | Exact workflow and bounded policy receipt | `signer-workflow-substitution`, `runner-job-substitution`, `strict-policy-unproven`, `hosted-policy-missing` |
| False independence claim | Separate-operator or crypto-job claim becomes true | Workflow provenance was confused with organizational custody | Restore explicit zero and preserve the gap | Both claims remain false | `operator-claim-unsupported`, `job-identity-claim-unsupported` |
| Bundle replay | Both bundle digests are identical | One signed object was presented for two producers | Reject and retain both input artifacts | Two distinct bundles cover two exact subjects | `attestation-bundle-reused` |
| Authority escalation | Any evidence claims deployment or production trust | Provenance was confused with authorization | Revoke the result and restore denials | All authority fields remain false | `authority-escalation` |

The universal matrix is 218/218 with zero gaps. HoloDeck preserves 22 sanitized
Black Box frames: one rehearsed path and 21 holds. Twelve related signals
correlate into at most one probable-cause incident, a 92% operator-alert
reduction. The shared-cooling proof remains sample 19 versus isolated threshold
sample 46, a 27-sample lead, with no production mutation.

## Prior-Art Field Report

Research and source inspection were refreshed on 2026-12-14.

| Candidate | Actual code or documentation inspected | Capability, maturity, fit, security and dependency weight | License / provenance | Recommendation |
|---|---|---|---|---|
| [GitHub artifact attestations](https://docs.github.com/en/actions/concepts/security/artifact-attestations) | Official security model, public/private Sigstore distinction, verification warning, SLSA-level guidance | Native to the existing CI platform and actively maintained. Certificates bind workflow identity; attestations do not prove artifact safety. Public repositories also receive public transparency evidence. CI-service dependency only; no runtime weight. | GitHub service documentation; no code copied. | **Adopt narrowly for public receipt provenance, never as safety or operator independence.** |
| [`actions/attest` v4.2.2](https://github.com/actions/attest/releases/tag/v4.2.2) | README, `action.yml`, release history, subject handling, bundle output, permissions and actual dependency manifest | Official active action, tests and security updates. Uses short-lived OIDC and emits a portable Sigstore bundle. A known Windows checksum parsing issue reinforces explicit `subject-path`; TruePanel does not use `subject-checksums`. Pinned CI-only dependency. | MIT. Workflow reference and immutable commit retained; no source copied. | **Adopt pinned behind the TruePanel adapter.** |
| [GitHub CLI attestation verifier](https://cli.github.com/manual/gh_attestation_verify) | Command implementation, enforcement flags, JSON contract, certificate/timestamp trust warning | Mature official verifier already installed on hosted runners. It validates subject bytes, Sigstore chain, identity and policy. Its documentation explicitly warns that predicates are workflow-controlled. CI-only tool, replaceable through normalized receipt interface. | MIT for `cli/cli`; no code copied. | **Adopt for cryptography and identity policy; independently bind the subject.** |
| [Sigstore Fulcio OIDC](https://docs.sigstore.dev/certificate_authority/oidc-in-fulcio/) | OIDC issuer and GitHub workflow certificate-identity semantics | Keyless short-lived identity removes stored signing credentials. Public-good Fulcio/Rekor are external availability and trust dependencies, so failure must hold rather than bypass. | Apache-2.0 ecosystem; no code copied. | **Adopt the keyless identity path and preserve offline-verifiable bundles.** |
| [in-toto attestation model](https://in-toto.io/) | Subject/predicate separation and signed statement model | CNCF-graduated provenance vocabulary with strong portability. Full layouts and functionary deployment would add weight without distinct operators. | Apache-2.0; generated statement consumed, no schema implementation copied. | **Adopt the standard subject model, not a new runtime framework.** |
| [SLSA build provenance v1](https://slsa.dev/spec/v1.2/build-provenance) | Build model, `builder.id`, source and artifact provenance requirements | Precise distinction between provenance and trust. GitHub says attestations alone provide Build L2; reusable trusted builders are needed for stronger isolation. | Specification repository is Apache-2.0; no code copied. | **Adopt vocabulary and predicate type; keep trusted-builder gap visible.** |
| [Sigstore root-signing](https://github.com/sigstore/root-signing) | Staged keyholder ceremonies, client tests, publication workflow and hardware custody practices | Best operational precedent for future real custodians. Too consequential to simulate as accomplished and not embeddable as a shortcut. | Apache-2.0; no workflow copied. | **Collaboration and commissioning model for the later human ceremony.** |

### Build versus adopt, provenance, and notices

TruePanel adopts the maintained cryptographic implementation rather than
building X.509, DSSE, Fulcio, Rekor or TUF verification. All decision semantics,
normalization, recovery guidance, deterministic scenarios, UI and evidence are
original TruePanel code behind `runner_attestation_consensus`. The only new
third-party behavior is the pinned MIT `actions/attest` CI action and the
already-hosted MIT GitHub CLI. No third-party source, credentials, binary, or
runtime package was vendored; links, versions, licenses and immutable action
provenance are retained here.

### Rejected and failed paths

- Attesting the original ceremony bundle was rejected: the security boundary
  under test is the independently produced runner receipt.
- `subject-checksums` was rejected because explicit paths avoid platform newline
  parsing ambiguity and accidental multi-subject expansion.
- Trusting predicate metadata as non-forgeable was rejected after inspecting
  GitHub CLI's source and warning; certificate identity, verified timestamps and
  exact local subject bytes carry the gate.
- Fetching attestations by digest during consensus was rejected; saved bundles
  make the reviewed evidence portable and prevent a later API result from
  changing the same-run decision.
- Granting workflow-wide OIDC or attestation writes was rejected; only the two
  producer jobs receive them.
- Claiming two certificates prove two jobs or operators was rejected; the
  signer identity is one repository workflow and both gaps remain explicit.
- Custom Cosign scripts, OPA, another Sigstore library and a production runtime
  dependency were rejected as redundant weight for the bounded policy.
- Automatic publication, deployment or trust promotion remains prohibited.

### Collaboration opportunity

The strongest near-term collaboration target is the `actions/attest` and GitHub
CLI attestation maintainers: JT could ask them to review job-scoped provenance
and reusable-workflow isolation for two independent verifier roles. The later
custody target is Sigstore root-signing's keyholder community. Nobody was
contacted and nothing was posted externally.

## Safety and strongest next step

This work touched only source, deterministic fixtures and hosted CI. It made no
live-host request, deployment, service change, hardware action, pool/disk
operation, network reconfiguration, boot-task change or security weakening.
The strongest next step is a protected reusable verifier workflow administered
outside the caller branch, followed by executing the exact receipt interface in
separately administered organizations. Only then should reviewed people use
independently held hardware-backed keys in a supervised staging-only ceremony.

## Review boundary and reproduction

This follow-up is intentionally stacked on draft PR #303, which is stacked on
the earlier AEGIS chain rooted at frozen PR #78. It does not update, retarget,
merge, close, or change metadata on any predecessor. Reviewers can reproduce
the bounded evidence without a live NAS or a signing credential:

```bash
python -m truepanel.holodeck.aegis_attested_runner_consensus \
  --output /tmp/aegis-attested-runner-consensus-checkride-v1.json
diff -u docs/evidence/aegis-attested-runner-consensus-checkride-v1.json \
  /tmp/aegis-attested-runner-consensus-checkride-v1.json
pytest -q tests/test_aegis_attested_runner_consensus.py \
  tests/test_aegis_cross_runner_quorum_consensus.py
python -m truepanel.hangar validate --root .
node --check truepanel/web/static/reliability-view.js
```

The two real Sigstore issuance and verification paths intentionally run only in
hosted CI, where the short-lived GitHub Actions OIDC identity exists. Local
HoloDeck covers the complete policy and recovery matrix deterministically but
does not manufacture a certificate or claim to have contacted Fulcio or Rekor.
