# AEGIS dual TUF client consensus

## Outcome

This follow-up makes the recovered-root consumer boundary implementation-diverse. The same ephemeral, signed, zero-network TUF repository is verified by python-tuf 7.0.1 and go-tuf/v2 2.4.2. A TruePanel-owned adapter accepts the result only when both distinct clients agree on the exact publication-evidence target and both preserve the full adversarial verdict set. It does not treat implementation agreement as production trust.

The Recovery Coverage Matrix advances from 31/31 to 38/38: missing second client, duplicate implementation, version downgrade, target-digest disagreement, negative-coverage disagreement, unsafe acceptance, and authority escalation all hold. The original four repository faults remain exercised inside each client oracle. No disagreement is accepted; the shared-cooling proof remains sample 19 versus isolated threshold 46, a 27-sample lead.

## Architecture and evidence flow

The python-tuf oracle now optionally exports the exact repository it generated. go-tuf reads those bytes through a custom in-memory/filesystem fetcher implementing its public `Fetcher` interface. Its synthetic URLs are never sent to a network transport. Both receipts are stable, content-addressed summaries; `truepanel.aegis.tuf_client_consensus` is the replaceable packaged boundary. HoloDeck mutates only receipt copies and preserves the reviewed receipt and checkride under `docs/evidence`.

The Mission Control Reliability view adds a mobile-safe **Dual Client Consensus** panel showing the active simulated incident, likely disagreement cause, supporting clients and digest, safest next action, rehearsal state, and the remaining governed-endpoint and production-root gaps.

## Prior-Art Field Report

| Candidate | Actual source/docs inspected | Capability and maturity | Fit / dependency / security | License and obligation | Recommendation |
| --- | --- | --- | --- | --- | --- |
| [go-tuf/v2 2.4.2](https://github.com/theupdateframework/go-tuf/tree/v2.4.2) | updater, config, fetcher, example, module and release notes | Active Go reference implementation; client workflow, consistent snapshots, delegations and TAP 4 | Excellent independent client; CI-only Go graph; custom fetcher keeps fixture offline; v2.4.2 includes duplicate-key threshold fix | Apache-2.0; retain notice and license attribution | **Adopt as the second replaceable development oracle** |
| [python-tuf 7.0.1](https://github.com/theupdateframework/python-tuf/tree/v7.0.1) | Updater, FetcherInterface, tests and security model inspected in predecessor | Mature reference client already proving bootstrap, refresh and target integrity | Excellent first oracle; Python/cryptography remain CI-only | Apache-2.0; preserve notice | **Retain as first oracle** |
| [TUF specification](https://theupdateframework.github.io/specification/latest/) | detailed client workflow and consistent snapshot rules | Normative rollback, freeze, mix-and-match and integrity invariants | Required common contract, but not an implementation-independent result | CC-BY 4.0 documentation | **Adopt invariants; do not call spec conformance a second oracle** |
| [go-tuf TAP 4 multirepo](https://pkg.go.dev/github.com/theupdateframework/go-tuf/v2/metadata/multirepo) | package and example documentation | Multiple repository consensus over entrusted targets | Promising future governed publisher abstraction; premature while publishers are local simulations | Apache-2.0 | **Adapt later after independent roots/endpoints exist** |
| [tuf-js](https://github.com/theupdateframework/tuf-js) | project documentation and implementation listing | Maintained JavaScript TUF client | Adds a third ecosystem but saves less verified time than the native Go updater today | MIT | **Defer; useful future tie-breaker** |
| [rust-tuf](https://github.com/awslabs/tough) | public project documentation and implementation listing | Production-oriented Rust TUF client | Strong implementation diversity, but heavier toolchain and no advantage for this compact fixture | Apache-2.0 / MIT (project-dependent) | **Defer** |

The legacy `go-tuf` v0.7 line was rejected because upstream marks it deprecated and difficult to maintain. The experimental go-tuf CLI was rejected because its reset command owns local directories and its URL-first interface adds no value over the library fetcher. Copying go-tuf's internal repository simulator was rejected because it is test-only upstream code and would blur provenance. A live demo repository was rejected because it would introduce network availability and unrelated trust roots. Notary/Notation, Sigstore and Uptane remain architectural comparisons, not substitutes for replaying the exact TUF repository.

No third-party source code, schema, key, credential, binary or service was copied. The prototype imports go-tuf only through its public API, pins v2.4.2, records an Apache-2.0 notice in `development/interop/go-tuf-client/THIRD_PARTY_NOTICES.md`, and does not alter the TruePanel wheel or runtime dependency graph. The TruePanel fetcher, receipt schema, consensus policy, checkride, UI, tests and evidence are original and replaceable.

The most promising collaboration opportunity is the go-tuf and python-tuf maintainers: JT could propose this compact cross-client offline fixture as an interoperability regression, especially around duplicate-key threshold handling and identical negative verdicts. TAP 4 maintainers are the best follow-on contact once separately governed repositories exist. No maintainer was contacted and nothing was posted externally.

## Failed paths and limits

- A local Go compiler was not available in the execution workspace, so hosted CI is the authoritative compilation and module-resolution gate.
- Client agreement cannot detect a shared specification misunderstanding or common fixture-authoring bug; deterministic negative cases reduce but do not eliminate that risk.
- The wrong-bootstrap Go mutation is deliberately malformed, while python-tuf uses a distinct valid root. Both prove fail-closed bootstrap behavior, but a future corpus should add valid cross-signed root-confusion cases to both.
- Two implementations do not prove independent operators, publication channels, keys, time sources or network paths.

No deployment, live-host access, service or boot-task change, storage/network mutation, hardware actuation, credential access, or trust promotion occurred. The strongest next step is to serialize the actual recovered version-four root into the common repository and run the same dual-client consensus against three independently governed publication endpoints under a two-of-three availability policy.
