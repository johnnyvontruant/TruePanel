# AEGIS Policy-Root Quorum Consensus

This increment closes the implementation-diversity gap left by the 3-of-5
policy-root ceremony. A dependency-free Go verifier independently parses the
same public bundle, requires canonical manifest bytes, fingerprints actual
public-key material, verifies three Ed25519 approvals, and applies the fixed
five-key/threshold-three policy. A TruePanel-owned consensus adapter refuses to
prefer either result when Python/OpenSSL and Go disagree.

It remains an offline HoloDeck rehearsal. Both verifiers run in one CI custody
boundary, the five signers are ephemeral software fixtures, separately operated
custodians remain zero, and the receipt grants no publication, deployment,
runtime, storage, network, production-trust, or hardware authority.

## Architecture and CI contract

The existing HoloDeck exporter remains the sole fixture generator. It writes one
canonical ceremony, the exact root-v2 bytes, five public keys, and three
approvals, then destroys every private key. The Python/OpenSSL verifier and the
new Go-standard-library verifier independently consume those public bytes. The
consensus adapter compares the root and ceremony digests, fixed roster size,
threshold, valid unique signer count, implementation identity, negative corpus,
and authority floor.

The terminal `policy-root-quorum-consensus` CI job downloads only same-run
artifacts, runs all Go negative tests, executes the Go oracle, evaluates the
Python/Go receipts, reproduces deterministic HoloDeck evidence, and preserves
the three public receipts. A new actionable quorum change cannot pass this gate
without recovery guidance, verification criteria, negative simulation coverage,
and exact cross-implementation agreement.

## Recovery Coverage Matrix

| Fault | Detection | Evidence-backed diagnosis | Safest recovery guidance | Machine-verifiable resolution | HoloDeck regression |
|---|---|---|---|---|---|
| Valid 3-of-5 ceremony | Both statuses, digests and counts agree | Two implementations independently accept the exact bytes | Preserve public receipts; grant no operational authority | Consensus status is `POLICY_ROOT_QUORUM_CONSENSUS_REHEARSED` | `python-go-quorum-consensus` |
| Python verifier holds | Python status is not rehearsed | Primary verifier rejected the ceremony | Quarantine both receipts and retain root v1 | Fresh Python receipt passes the unchanged bundle | `python-quorum-held` |
| Go verifier holds | Go status is not rehearsed | Independent verifier rejected the ceremony | Preserve the counterexample; do not prefer Python | Fresh Go receipt passes the unchanged bundle | `go-quorum-held` |
| Wrong Go receipt schema | Exact schema mismatch | Receipt cannot be interpreted under the reviewed contract | Regenerate with the pinned oracle | Exact v1 schema is restored | `go-receipt-schema-invalid` |
| Duplicate implementation identity | Oracle identity is not Go stdlib | Two receipts may come from one implementation family | Require the reviewed Go binary and preserve identity | Distinct Python/OpenSSL and Go identities appear | `duplicate-implementation-identity` |
| Ceremony digest divergence | Receipt digests differ | Verifiers evaluated different manifest bytes | Quarantine and restart from one canonical manifest | Both SHA-256 values agree | `ceremony-consensus-failure` |
| Root digest divergence | Receipt digests differ | Verifiers evaluated different root-v2 bytes | Retain root v1 and replace the substituted bundle | Both root-v2 SHA-256 values agree | `root-consensus-failure` |
| Roster cardinality divergence | Either receipt does not report five keys | Authorized signer set is incomplete or altered | Restore the reviewed five-key manifest | Both receipts report five | `roster-consensus-failure` |
| Threshold downgrade | Either receipt does not report threshold three | Availability pressure weakened policy | Restore threshold three; never accept a fallback | Both receipts report three | `threshold-consensus-failure` |
| Unique signer divergence | Either receipt does not report three valid unique keys | Duplicate, invalid, or unauthorized approval affected counting | Replace only the faulty approval and restart the round | Both report three valid unique signers | `valid-signer-consensus-failure` |
| Signature coverage loss | Go does not verify three approvals | Cryptographic path was incompletely exercised | Re-run all three exact approvals | Go reports three verifications | `signature-coverage-incomplete` |
| Negative corpus loss | Fewer than twelve Go hold cases | A new unsafe path could silently ship | Restore and execute the complete mutation suite | Twelve named holds are present | `negative-coverage-incomplete` |
| Runtime dependency escalation | Either receipt reports a runtime dependency | Development oracle leaked into production design | Remove runtime linkage and keep the adapter replaceable | Both receipts report false | `runtime-dependency-escalation` |
| Verification network call | Either receipt reports a network call | Result is no longer deterministic or isolated | Re-run entirely from preserved public bytes | Both receipts report zero | `verification-network-call` |
| Authority escalation | Either receipt claims trust or deployment authority | Verification was confused with authorization | Revoke the receipt and restore explicit denials | All authority fields remain false | `authority-escalation` |
| Unsafe acceptance | Either receipt reports an unsafe acceptance | The negative corpus exposed a fail-open path | Quarantine the implementation and keep root v1 | Both report zero unsafe acceptances | `unsafe-acceptance` |

The accepted matrix is 176/176. Sixteen sanitized Black Box frames preserve one
pass and fifteen fail-closed counterexamples. Ten related signals correlate to
at most one incident, a 90% alert reduction. The retained cooling proof still
identifies the shared cause at sample 19 versus isolated thresholds at sample 46,
a 27-sample lead.

## Prior-Art Field Report

Research and source inspection were refreshed on 2026-12-12.

| Candidate | Actual material inspected | Capability or lesson | Fit, maturity, and dependency | License / provenance | Recommendation |
|---|---|---|---|---|---|
| [TUF specification](https://theupdateframework.github.io/specification/latest/) | Root metadata, threshold counting, unique key IDs, expiry and rollback requirements | Threshold members must be unique and policy must remain explicit | CNCF Graduated; exact semantic fit, but a complete updater is unnecessary | Specification plus MIT/Apache-2.0 implementations; no code copied | **Adopt the invariants.** |
| [go-tuf v2](https://github.com/theupdateframework/go-tuf) | `metadata/metadata.go` and duplicate-key tests at commit `af8c75e`; verifier fingerprints PKIX public-key bytes before threshold counting | Key-record aliases must not let one private key satisfy multiple slots | Active, well-tested Go TUF implementation; importing its metadata model would add unrelated roles | Apache-2.0; no source, schema, or dependency incorporated | **Adapt public-key fingerprinting and test shape.** |
| [go-tuf threshold advisory](https://github.com/theupdateframework/go-tuf/security/advisories/GHSA-fphv-w9fq-2525) | Published threshold-zero vulnerability and v2.3.1 fix | Parser validity is part of trust; zero or negative thresholds must never pass | Directly relevant failure history from a mature project | Advisory only; no code copied | **Require exactly 3, not merely “enough.”** |
| [Sigstore root-signing](https://github.com/sigstore/root-signing) | Current signing-event, staging, publication, and client-test workflow | A ceremony is not complete until staged clients verify the published result | Actively operated public trust root; KMS/YubiKey machinery is too heavy for this fixture | Apache-2.0; no workflow copied | **Keep as the operational commissioning model.** |
| [SLSA Verifier](https://github.com/slsa-framework/slsa-verifier) | Standalone Go verifier and verification-summary model | A replaceable verifier can emit a narrow machine-consumable verdict | Mature provenance tooling, but its attestation domain does not verify this ceremony | Apache-2.0; no component imported | **Adapt narrow receipt boundaries only.** |
| [Uptane 2.1](https://uptane.org/docs/latest/standard/uptane-standard) | Unique-key threshold and full-versus-partial verification guidance | Partial verification cannot safely replace complete root processing | Mature safety-oriented standard; automotive roles are unrelated weight | Standard; implementations vary; no code copied | **Architectural cross-check only.** |
| [in-toto Witness](https://github.com/in-toto/witness/blob/main/docs/concepts/policy.md) | Signed policies and fail-closed collection verification | Future independently operated policy carrier and receipt consumer | Active CNCF project; Rego, attestors, and service surfaces exceed this need | Apache-2.0; no code copied | **Future interoperability target.** |
| [securesystemslib](https://github.com/secure-systems-lab/securesystemslib) | Pluggable signing and Ed25519 verification interfaces | Strong replaceability precedent across key backends | Mature and already studied in earlier AEGIS conformance work; another crypto wrapper adds no diversity here | MIT; no code copied | **Do not add to this path.** |

### Build versus adopt and provenance

The legitimate shortcut was the design of go-tuf's public-key fingerprinted
threshold accounting, combined with TUF's exact unique-key rule and Sigstore's
staged ceremony model. TruePanel implemented an original, compact verifier using
only Go's standard library behind a TruePanel-owned receipt interface. No
third-party code, schema, binary, service, fixture, or dependency was
incorporated, so there is no third-party notice to add and the verifier remains
replaceable.

### Rejected and failed paths

- Importing go-tuf was rejected because this compact ceremony is not TUF
  metadata and a full updater would add unrelated roles and parsing surface.
- Reusing the Python canonicalizer or OpenSSL subprocess from Go was rejected
  because it would erase implementation diversity.
- Counting manifest key IDs without fingerprinting public-key bytes was rejected;
  aliases must not turn one key into multiple custodians.
- Accepting any positive threshold was rejected after the go-tuf threshold-zero
  advisory; this policy requires exactly three.
- Preferring the available verifier during disagreement was rejected; consensus
  must hold.
- Network verification, KMS access, automatic publication, and runtime embedding
  were rejected because they weaken deterministic isolation or grant authority.
- Calling two CI processes independent operators was rejected; separately
  operated verifier runners and custodians both remain zero.

### Collaboration opportunity

go-tuf maintainers are the strongest collaboration target for review of
canonical JSON, public-key aliasing, and threshold edge cases. Sigstore
root-signing maintainers are the strongest second target for ceremony-round and
hardware-custody commissioning. JT could approach both with this sanitized
public fixture; nobody was contacted.

## Safety and strongest next step

No live host, service, storage, network, or hardware path is used. No deployment,
publication, mutation, or trust promotion occurs. The strongest next step is to
run these exact two verifier interfaces on separately operated runners, then
replace the five ephemeral keys with reviewed identities on independently held
hardware-backed devices during a supervised staging-only ceremony.
