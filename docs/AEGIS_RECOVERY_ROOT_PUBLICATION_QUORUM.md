# AEGIS recovered-root publication quorum

## Outcome

This increment closes the next simulated distribution gap after custodian
compromise recovery. Three purpose-bound HoloDeck publishers serve one exact
content-addressed version-4 recovery statement. A client accepts only two or
more valid receipts from distinct governed publisher identities on their bound
channels. One unavailable publisher is tolerated; one publisher alone, stale
or skipped versions, split views, duplicate identities or channels, signature
substitution, policy downgrade, and authority escalation remain HOLD.

The statement binds the exact predecessor compromise-recovery evidence digest,
recovery profile, root version, publisher roster, channel roster, and fixed
2-of-3 threshold. Each publisher signs the same canonical bytes in a dedicated
OpenSSH SSHSIG namespace. Temporary directories and ephemeral Ed25519 keys are
fixtures, not independent services, durable mirrors, people, or production
trust.

## Architecture and measurements

| Measure | Result |
| --- | ---: |
| Deterministic scenarios | 18 |
| PASS / expected HOLD | 3 / 15 |
| Publisher policy | 2 of 3 exact-content receipts |
| Publisher failure tolerance | 1 unavailable publisher |
| Recovered-root version | 4 |
| Recovery Coverage Matrix | 24/24 trusted, 0 gaps |
| Single-publisher acceptances | 0 |
| Split-view acceptances | 0 |
| Stale/skipped-version acceptances | 0 |
| Duplicate/untrusted-publisher acceptances | 0 |
| Substitution/downgrade/authority acceptances | 0 |
| Physical publisher-independence validations | 0 |
| Physical power-loss validations | 0 |
| Shared-cooling detection | sample 19 vs threshold 46; 27-sample lead |
| Runtime writes / network calls / deployments / hardware actions | 0 / 0 / 0 / 0 |

## Prior-Art Field Report

Research and actual source/documentation inspection were refreshed on
2026-11-28.

| Candidate | What it teaches or supplies | Capability, maturity, fit, and weight | License / provenance | Recommendation |
| --- | --- | --- | --- | --- |
| [TUF specification](https://theupdateframework.github.io/specification/latest/) and [python-tuf Updater](https://github.com/theupdateframework/python-tuf/blob/7fda3fe7c9fb8b3346b08afc213f26a4bb819add/tuf/ngclient/updater.py) | Trusted local bootstrap root, monotonic root updates, hash/version verification, consistent snapshots, and replaceable fetchers. | Mature, security-reviewed client design and the closest future wire format. A full repository, timestamp/snapshot roles, HTTP fetcher, and cache are unnecessary for this offline recovery reference. | Specification plus MIT OR Apache-2.0 implementation. `Updater` source and documentation were inspected; no code or schema copied. | **Adapt bootstrap, version, and exact-content invariants now; evaluate python-tuf when a real repository exists.** |
| [Sigstore root-signing](https://github.com/sigstore/root-signing/blob/7c3ca5d92ba91c779439e2220c393ad95a5ab70b/README.md) | Staging before a signing event, preproduction publication, generic and client-specific tests, then production publication. | Strongest operating example for distributing a recovery root. Its GitHub/KMS/TUF/CDN system remains disproportionate before TruePanel has governed publishers. | Apache-2.0. README, orchestration playbook, workflows, and repository operation inspected; none copied. | **Adapt test-before-publication and explicit stages; do not embed.** |
| [C2SP tlog-witness](https://c2sp.org/tlog-witness@v1.1.0) and [transparency-dev/witness](https://github.com/transparency-dev/witness/blob/4aa9dadc1f0b90fffe4ede1c2cc939ef76ccfd38/witness/witness.go) | Persist the latest trusted checkpoint, reject stale or same-size/different-root views, verify consistency, then cosign. | Excellent split-view semantics and active code/tests. It protects append-only logs rather than distributing one TUF-style root reference. | Apache-2.0 implementation; source errors, update path, signature checks, and tests inspected. No code copied. | **Adapt explicit stale/root-mismatch errors; retain the existing witness adapter for logs.** |
| [Sigsum policy](https://github.com/sigsum/sigsum-go/blob/972ccc45083b84326124cdc6eedc4123bdaa6e17/pkg/policy/config.go) | Named logs and witnesses, nested threshold groups, and an end-user quorum rule. | Small, legible, mature policy model with exhaustive quorum tests. Adding Go and Sigsum wire formats would not prove publisher independence. | BSD-2-Clause. Policy parser, tests, monitor limitations, and CLI behavior inspected; no code copied. | **Adapt the explicit end-user quorum concept; do not import.** |
| [SCITT RFC 9943](https://www.rfc-editor.org/rfc/rfc9943.html) | One statement can collect receipts from multiple independent transparency services; relying parties choose trusted services and policy. | Standards-track architecture with strong multi-service semantics. COSE receipts and VDS operation would add a second envelope and trust stack. | IETF standard; architectural guidance only. | **Keep a migration path to aggregated receipts; do not claim SCITT conformance.** |

### Incorporated shortcut and provenance

The implementation adapts TUF's trusted-bootstrap and monotonic-version ideas,
Sigstore's staging/test-before-publication workflow, C2SP's explicit split-view
failure, Sigsum's relying-party quorum, and SCITT's multi-receipt aggregation.
All schemas, policy, fixtures, evidence, tests, and UI contracts are new
TruePanel code. No external source, dependency, protocol schema, binary, key,
credential, dataset, service, or network path was incorporated. System OpenSSH
remains behind the existing TruePanel-owned signing interface.

### Rejected and failed paths

- Accepting a single healthy mirror was rejected because it cannot expose a
  split view or tolerate one unavailable publisher.
- Counting two receipts from one identity or channel was rejected.
- Majority-by-digest without authenticated identities was rejected because an
  attacker could invent publishers.
- Trusting the newest numeric version without exact predecessor evidence was
  rejected as rollback/skip-prone.
- Treating TLS endpoints or DNS names as proof of independent operation was
  rejected.
- Full TUF, Sigstore, Sigsum, SCITT, cloud-KMS, or CDN integration was rejected
  until real governed publishers and an approved network boundary exist.
- The three temporary directories are not called mirrors, availability zones,
  separate operators, or durable storage.

## Collaboration and remaining gates

The strongest collaboration opportunity is a joint design review with
python-tuf and Sigstore root-signing maintainers: define the smallest client
bootstrap and publication profile for a low-frequency NAS recovery root, then
review whether two-of-three independently operated endpoints plus the existing
transparency witnesses provide a defensible migration path.

No deployment occurred. The next gate is three independently governed
publication endpoints with separately controlled keys, a real version-4 root
export, client bootstrap/refresh interoperability tests, notification and
inventory policy, and then controlled physical power-loss recovery on the
intended storage stack.

## Reproduction

```bash
pytest -q tests/test_aegis_recovery_root_publication_quorum.py
python -m truepanel.holodeck.aegis_recovery_root_publication_quorum \
  --output /tmp/aegis-recovery-root-publication.json
diff -u docs/evidence/aegis-recovery-root-publication-quorum-checkride-v1.json \
  /tmp/aegis-recovery-root-publication.json
```
