# AEGIS standard-client interoperability

## Outcome and architecture

This increment closes one narrow gap left by the recovered-root publication quorum: an independent, pinned implementation now proves that the exact publication evidence can be securely bootstrapped, refreshed, located, downloaded, and byte-verified as a TUF target. The oracle is isolated to development and CI. A small TruePanel-owned receipt interface is the only boundary consumed by packaged code, so `python-tuf` can be removed or replaced without changing the runtime.

The same-run contract is: PR #289 publication artifact → offline `python-tuf` 7.0.1 oracle → exact receipt → HoloDeck receipt checkride → preserved evidence. The custom fetcher serves memory only. It records five requests and makes zero network calls. No key, metadata, service, dependency, or authority is installed on BattleStation.

## Recovery Coverage Matrix progress

The matrix advances from 24/24 to 31/31. The standard client passes one embedded-root bootstrap, timestamp/snapshot/targets refresh, and exact target download. It rejects four lower-level faults: substituted target bytes, missing target, substituted snapshot metadata, and a wrong bootstrap root. The TruePanel receipt boundary additionally holds target-digest substitution, client-version downgrade, reduced negative coverage, unsafe acceptance, network authority, and deployment authority. Unsafe acceptances remain zero.

The original cooling scenario remains bound to the evidence: the shared cooling hypothesis appears at sample 19, while isolated thresholds do not align until sample 46, preserving a 27-sample lead.

## Mission Control Reliability

The mobile drawer now surfaces the standard client version, verification chain, exact target evidence, likely HOLD causes, safest next action, and the remaining production gap. The existing 760 px responsive contract covers the new panel. The panel says `REHEARSED`, not production trusted.

## Prior-Art Field Report

| Candidate | Actual material inspected | Capability and fit | Maturity / maintenance / tests | License and dependency posture | Recommendation |
|---|---|---|---|---|---|
| [python-tuf](https://github.com/theupdateframework/python-tuf) | `tuf/ngclient/updater.py`, `tuf/ngclient/fetcher.py`, `examples/manual_repo/basic_repo.py`, release commit for 7.0.1 | Embedded bootstrap, full root→timestamp→snapshot→targets workflow, replaceable fetcher, verified target download | Production/stable classifier; 7.0.1 released September 2026; extensive conformance and updater tests | MIT OR Apache-2.0; CI-only `tuf==7.0.1`, `cryptography==46.0.3`; no copied code | **Adopt narrowly** as an independent development oracle behind TruePanel's receipt interface |
| [TUF specification](https://theupdateframework.github.io/specification/latest/) | detailed client workflow and consistent snapshot sections | Normative rollback, freeze, mix-and-match, and target integrity model | Mature specification with multiple implementations | Specification/idea only | **Adopt the security invariants** |
| [Uptane](https://uptane.org/docs/standard/uptane-standard) | deployment and ECU verification model | Adds compromise-resilient automotive roles and secondary verification | Mature domain standard, but materially heavier than a NAS recovery-root client | Specification use; integration weight is high | **Adapt ideas later**, especially separation of download and install authority |
| [Notary Project](https://github.com/notaryproject/notation) | Notation client architecture and trust policy documentation | Strong artifact-signing UX and registry integration | Active CNCF project with broad platform support | Apache-2.0; container-registry concepts do not match this exact root-distribution problem | **Do not integrate here**; retain as policy/UI inspiration |
| [Sigstore root-signing](https://github.com/sigstore/root-signing) | staged root generation and client test workflow | Demonstrates test-before-production publication ceremonies | Active ecosystem with operational practice | Apache-2.0; ceremony tooling is not a drop-in TruePanel client | **Adapt workflow**, not code |
| [go-tuf](https://github.com/theupdateframework/go-tuf) | repository and client documentation | Independent native implementation suitable for a second oracle | Maintained, tested, but adds a Go toolchain and parallel fixture work | MIT | **Next oracle**, not needed to prove this increment |

### Build versus adopt

Building a second TUF verifier would duplicate subtle security checks and create false confidence. The best shortcut is therefore a real standards client, but only as a replaceable CI oracle. TruePanel owns the stable receipt schema, exact predecessor binding, fail-closed policy, HoloDeck mutations, Mission Control interpretation, and all operational authority decisions.

### Provenance and notices

No third-party source, test fixture, schema, key, or metadata is copied. The integration calls public APIs learned from upstream documentation and examples. The upstream package is installed only in the isolated CI job under its MIT OR Apache-2.0 license. Runtime package metadata and appliance dependencies are unchanged. If the oracle is ever redistributed rather than downloaded during CI, its license texts and dependency notices must accompany it.

### Rejected paths

- A home-grown verifier was rejected because it would not be independent and would recreate security-critical client logic.
- The upstream test-only `RepositorySimulator` was not copied because its role is test support, not a supported public integration surface; TruePanel's 25-line memory fetcher implements the documented public `FetcherInterface` instead.
- Uptane was rejected as a direct dependency because Director/Image role machinery is excessive for this evidence-consumption gate.
- Notary/Notation was rejected because OCI registry identity and artifact semantics do not match consecutive TUF root bootstrap.
- Live HTTP mirrors were rejected because they would add network behavior without proving independent governance.
- Random ephemeral keys are intentionally excluded from the stable receipt; the oracle asserts verified behavior, not production key custody.

### Collaboration opportunity

The strongest project for JT to approach is the python-tuf/TUF maintainers: ask whether a compact offline conformance fixture for post-compromise root bootstrap and exact target recovery would be useful upstream. A second high-value contact is go-tuf for an independent native-client replay of the same fixture. No maintainer was contacted and nothing was posted externally.

## Failed paths and open risks

The first local run correctly failed because python-tuf's minimal install does not include the cryptographic backend needed to create ephemeral signed metadata; the oracle now pins `cryptography==46.0.3` explicitly. This does not affect runtime. The proof still uses ephemeral keys, one process, memory transport, and one client implementation. It does not prove three governed endpoints, DNS/TLS behavior, notification policy, root inventory, offline key ceremony, a real version-four root export, native-client agreement, physical power-loss recovery, or production trust.

## Safety and next gate

No deployment, live-host access, network call, service change, boot-task change, storage mutation, hardware actuation, or trust promotion occurred. The strongest next step is to serialize the real recovered root as TUF metadata and replay the identical fixture through a second implementation such as go-tuf, still offline, before commissioning independently governed endpoints.
