# AEGIS TAP 4 publication consensus

## Outcome

This follow-up replaces the last single-repository assumption at the recovered-root consumer boundary with three separately generated TUF roots and a pinned go-tuf TAP 4 threshold search. The development oracle requires two repositories to describe the same target length and SHA-256, tolerates one unavailable or divergent publisher, and rejects insufficient or duplicate publisher evidence. It remains a zero-network HoloDeck rehearsal and does not claim that local fixture publishers are operationally independent.

The Recovery Coverage Matrix advances from 38/38 to 46/46. Ten deterministic scenarios pass exact 2-of-3 consensus and one-publisher failure tolerance, then hold missing oracle evidence, version downgrade, publisher substitution, threshold downgrade, shared roots, target disagreement, unsafe minority acceptance, and authority escalation. Shared-cooling detection remains sample 19 versus isolated threshold 46, a 27-sample lead.

## Architecture and evidence flow

`tap4_fixture_oracle.py` uses python-tuf 7.0.1 to build three repositories with independent ephemeral signing roots over the exact reviewed recovered-root publication target. It also exports a fourth deliberately divergent minority fixture. `go-tuf-multirepo` loads each repository through an offline TruePanel fetcher, refreshes the individual clients, and delegates target grouping, threshold counting, duplicate suppression, and conflict behavior to go-tuf v2.4.2's public `metadata/multirepo` implementation.

The upstream component is wrapped by stable TruePanel receipt schemas. The runtime wheel receives no Go or TUF dependency, and the oracle receives no network, deployment, storage, or hardware authority. CI regenerates all repositories, compiles the Go oracle, byte-compares both reviewed receipts, runs the HoloDeck checkride, and preserves the results.

## Prior-Art Field Report

| Candidate | What it supplies | Maturity / fit | License and obligation | Recommendation |
|---|---|---|---|---|
| [TAP 4](https://github.com/theupdateframework/taps/blob/master/tap4.md) | Accepted mapping and threshold algorithm for multiple roots | Exact architectural fit; standard explicitly requires separate roots and equal target length/hash | Community Specification License 1.0; used as specification guidance | Adopt the policy model |
| [go-tuf v2.4.2 multirepo](https://github.com/theupdateframework/go-tuf/blob/v2.4.2/metadata/multirepo/multirepo.go) | Maintained TAP 4 search, threshold grouping, duplicate suppression, target-conflict handling | Active, tested, lightweight development dependency; current source also validates repository names against traversal | Apache-2.0; retain license/attribution when distributed | Adopt behind the TruePanel oracle interface |
| [python-tuf 7.0.1](https://github.com/theupdateframework/python-tuf/tree/v7.0.1) | Independent repository construction and client verification | Active reference implementation already used by AEGIS | Apache-2.0; development-only pin and notice | Retain for independent fixture production |
| [tuf-js](https://github.com/theupdateframework/tuf-js) | Third-language client implementation | Active and small, but no immediate value beyond the existing two-client boundary | MIT; preserve notice if incorporated | Revisit as a third consumer, do not add now |
| [Tough](https://github.com/awslabs/tough) | Rust TUF implementation and operational tooling | Active, substantial dependency and toolchain; useful future diversity | Apache-2.0/MIT dual license; preserve selected license and notices | Revisit for a Rust oracle after endpoint governance exists |
| [in-toto](https://github.com/in-toto/in-toto) | Threshold functionary attestations and material/product binding | Strong adjacent model, but it attests pipeline steps rather than selecting among TUF repositories | Apache-2.0; no code incorporated | Use as architectural inspiration only |

Repository activity and licenses were checked from the actual GitHub repositories on 2026-12-01. The strongest shortcut is go-tuf's existing TAP 4 implementation: it avoids a new consensus algorithm while saving TruePanel from maintaining path matching, target grouping, threshold counting, and duplicate-repository behavior.

## Rejected candidates and failed approaches

- Copying go-tuf's internal repository simulator was rejected because it is test-only upstream behavior and would create provenance and maintenance debt.
- A live HTTP demo repository was rejected because it would make CI depend on external availability and grant unnecessary network authority.
- Treating three URLs or directories as three independent operators was rejected. The fixture proves distinct cryptographic roots only; physical and governance independence remain explicit gaps.
- Counting duplicate repository names toward threshold was rejected and rehearsed as a HOLD.
- A TruePanel-authored replacement for TAP 4 was rejected because the maintained upstream algorithm is compatible and already tested.
- Adding tuf-js, Tough, in-toto, Sigsum, or SCITT to the runtime was rejected as dependency weight without a current operational requirement.

The initial offline design considered constructing `multirepo.New` directly, but that constructor owns the production fetcher configuration. The clean replaceable adaptation instead builds independently verified updater instances with TruePanel's zero-network fetcher and passes them to the exported `MultiRepoClient` threshold API. This keeps transport isolation owned by TruePanel while leaving consensus behavior upstream.

## Collaboration opportunity

The most valuable outreach for JT is to the go-tuf and python-tuf maintainers: propose a small cross-client offline TAP 4 fixture covering independent roots, one unavailable repository, one minority split, duplicate repository entries, and exact target agreement. TruePanel should not contact or post externally without separate approval.

## Safety and remaining gaps

No live endpoint, BattleStation service, credential, production root, hardware controller, disk, pool, boot task, or network configuration is touched. The result proves deterministic client behavior, not separate organizations, DNS/TLS independence, partition recovery, production key custody, or physical power-loss durability.

The strongest next step is to define an operator-approved endpoint inventory and partition/freeze policy, then run this exact receipt contract against three separately governed read-only endpoints carrying the real recovered version-four root. Until then, production trust remains HOLD.
