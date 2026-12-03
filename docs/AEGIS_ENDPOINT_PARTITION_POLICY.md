# AEGIS endpoint partition and freeze policy

## Outcome

This follow-up closes the policy gap between an offline TAP 4 proof and future
separately operated publication endpoints. A TruePanel-owned inventory requires
three unique endpoint URIs, operators, trust roots, and network failure domains.
The evaluator fixes reference time at the beginning of each check, rejects
expired or rolled-back metadata, keeps the 2-of-3 threshold during failures, and
correlates endpoint observations into one evidence-backed incident.

The HoloDeck checkride has 12 deterministic scenarios: four safe rehearsals and
eight fail-closed holds. It tolerates one unavailable, frozen, or divergent
publisher while two fresh publishers agree exactly. It holds two-endpoint
partitions, partition-plus-split views, expired quorum, unattested time, shared
operator domains, metadata rollback, threshold downgrade, and authority
escalation. All 12 sanitized Black Box frames preserve the contributing signals.

The Recovery Coverage Matrix advances from 46/46 to 58/58. Three endpoint
signals produce at most one correlated incident, a 67% reduction from independent
operator alerts without discarding raw evidence. The inherited fan-degradation
scenario remains correlated at sample 19 versus isolated temperature thresholds
at sample 46, a 27-sample lead.

## Architecture

The endpoint inventory is data, not a network client. It describes the identity
and independence claims that a future operator must prove. The policy consumes
that inventory, the reviewed go-tuf TAP 4 receipt, a fixed attested reference
time, and three endpoint observations. Each observation is classified as a fresh
match, unavailable endpoint, freeze, split view, or rollback. The resulting
incident contains an explicit likely cause, confidence, supporting evidence,
safest next action, verification state, and sanitized Black Box frame.

HoloDeck owns every time and transport transition. No socket, DNS lookup, HTTP
request, credential, service, or packet filter is used. Passing means the safe
verification path was rehearsed; it never means the fixture endpoints are real
operators or that production trust is active.

## Prior-Art Field Report

Actual source, specifications, tests, and documentation were reviewed on
2026-12-02.

| Candidate | What it teaches or supplies | Maturity, fit, and dependency weight | License / obligation | Build versus adopt |
|---|---|---|---|---|
| [TUF specification](https://github.com/theupdateframework/specification/blob/master/tuf-spec.md) | Fixed update-start time, signed expiry, rollback rejection, malicious-mirror and freeze-attack model | Normative foundation and exact fit; no runtime package | Community Specification License 1.0; cite the specification | Adopt the security semantics |
| [go-tuf updater](https://github.com/theupdateframework/go-tuf/blob/v2.4.2/metadata/updater/updater.go) | Reference-time injection for tests and complete expiry/rollback workflow | Maintained and already pinned by the preceding oracle; no additional dependency | Apache-2.0; existing development notice remains authoritative | Retain as independent oracle; do not copy internals |
| [Uptane Standard](https://github.com/uptane/uptane-standard/blob/master/uptane-standard.md) | Latest securely attested time and independent Director/Image repository compromise model | Strong transfer from safety-critical disconnected systems; not a NAS runtime component | Standards guidance only; no code incorporated | Adapt the attested-time and independent-domain ideas |
| [Toxiproxy](https://github.com/Shopify/toxiproxy) | Deterministic timeout, latency, and connection-cut vocabulary for CI | Mature and focused, but a proxy process and sockets are unnecessary for a pure policy check | MIT; retain copyright and license if distributed | Adapt the fault vocabulary; defer the binary |
| [Prometheus Alertmanager](https://github.com/prometheus/alertmanager/blob/main/inhibit/inhibit.go) | Group related alerts and inhibit symptoms only when source and target share explicit labels | Mature incident-routing model; importing the service would be disproportionate | Apache-2.0; preserve license/NOTICE if code is copied | Adapt evidence grouping, not the service or code |
| [Chaos Mesh network partition](https://chaos-mesh.org/docs/simulate-network-chaos-in-physical-nodes/) | Directional partition, DNS, latency, and packet-loss experiment dimensions | Excellent future physical/VM rehearsal vocabulary; Kubernetes/privileged-agent weight is wrong for current CI | Apache-2.0 | Adapt scenario dimensions; do not install |
| [Hoverfly](https://github.com/SpectoLabs/hoverfly) | Exportable, editable API simulations and stateful response sequences | Useful if real read-only HTTP endpoints are commissioned; unnecessary now | Apache-2.0 | Revisit for captured endpoint replay |
| [in-toto ResourceDescriptor](https://github.com/in-toto/attestation/blob/main/spec/v1/resource_descriptor.md) | Bind a resource URI to an immutable digest and annotations | Clean provenance vocabulary; full attestation framework is not required for this fixture | Framework software Apache-2.0; specification/community terms apply; no code copied | Adapt URI-plus-digest identity |

### Adopted and adapted work

No new third-party code or runtime dependency was incorporated. The
implementation adapts TUF's fixed-time and expiry rules, Uptane's securely
attested-time boundary, Toxiproxy/Chaos Mesh partition vocabulary,
Alertmanager-style correlation, and in-toto URI-plus-digest identity. The policy,
inventory schema, receipt, HoloDeck mutations, UI, and tests are TruePanel-owned
and replaceable.

### Rejected candidates and failed approaches

- Running Toxiproxy, Chaos Mesh, or Hoverfly in this increment was rejected: it
  would add processes, sockets, privileges, and dependency weight without proving
  governance independence.
- Calling three local directories or `.invalid` URLs independent operators was
  rejected. The inventory explicitly says `governance_fixture` and
  `production_validated: false`.
- Lowering threshold from two to one during a partition was rejected and tested
  as a HOLD.
- Treating availability as freshness was rejected. A responsive endpoint with
  expired or stale metadata is classified as a freeze signal.
- Trusting the local wall clock silently was rejected. Missing attestation holds
  the result even when all endpoint digests agree.
- Muting endpoint evidence after correlation was rejected. Every classification
  remains in the incident and Black Box frame.
- A live DNS, TLS, CDN, or operator test was rejected because it would cross the
  approved simulation-only boundary.

## Collaboration opportunity

The most promising outreach for JT is a compact TAP 4 conformance corpus shared
with the TUF/go-tuf maintainers: three distinct roots, fixed time, one unavailable
repository, one frozen repository, one divergent repository, duplicate identity,
and exact 2-of-3 agreement. A future companion can express the same cases in
Toxiproxy or Chaos Mesh. No maintainer was contacted and nothing was posted.

## Safety and remaining gaps

No endpoint was contacted and no host, service, packet filter, DNS record, TLS
certificate, credential, storage object, boot task, fan, LCD, LED, pool, disk, or
network device was changed. Production trust, deployment, network mutation, and
hardware authority remain false.

The largest remaining gaps are real operator/key custody, DNS and TLS failure
domain independence, external time attestation, actual version-four root
publication, and controlled physical partition testing. The strongest next step
is a signed operator endpoint manifest with externally witnessed time and
certificate identities, then a read-only HoloDeck/record-replay check against
three separately operated staging endpoints. Live commissioning remains a
separate approval gate.
