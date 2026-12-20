# AEGIS Fulcio Claim Oracle

Date: 2026-12-19

Experiment: TP-EXP-0094

Branch: `feature/aegis-fulcio-claim-oracle`

## Outcome

AEGIS now parses the exact certificate embedded in each already-verified
Sigstore bundle with the current upstream Fulcio extension parser, then joins
that result back to the GitHub CLI verification result by bundle digest and all
overlapping certificate claims. OID `1.3.6.1.4.1.57264.1.24` binds the raw OIDC
token subject to the expected GitHub pull-request or ref policy. OID
`1.3.6.1.4.1.57264.1.23` remains empty and therefore grants no deployment
authority.

The parser does **not** verify signatures. GitHub CLI remains the cryptographic
verifier; the independent parser is accepted only when its exact bundle digest
and the fifteen claims also exposed by GitHub CLI agree. This prevents a parser
receipt from being substituted for verification.

## Recovery coverage and correlation

| Fault | Detection and evidence | Diagnosis | Safest action | Verification | HoloDeck |
|---|---|---|---|---|---|
| Token subject substitution | OID `.24`, trigger, source ref, bundle digest | Certificate belongs to another repository context | Quarantine both bundle pairs and compare event/ref | Two receipts must match expected subject | HOLD |
| Token-subject claim missing | Required parser output and normalized claim | Current verifier chain cannot prove raw subject | Preserve evidence and rerun; never reconstruct from environment | Claim must be present in both receipts | HOLD |
| Deployment environment injected | OID `.23` | Workflow asserted an unauthorized deployment target | Stop before recovery trust; review environment policy | Empty claim required for this no-deploy workflow | HOLD |
| Environment absence unproven | Explicit normalized absence claim | Parser or adapter did not establish certificate state | Rerun pinned parser on exact bundle | Both receipts must prove absence | HOLD |
| Parser drift | Dependency, version, license and wrapper identity | Unreviewed parser entered the trust chain | Restore pinned module and rerun tests | Fulcio `v1.10.2` required | HOLD |
| Certificate reused | Certificate SHA-256 across Linux and macOS bundles | Supposedly distinct attestations reused one certificate | Quarantine both artifacts and rerun isolated jobs | Certificate digests must differ | HOLD |

The accepted matrix advances from 247/247 to **254/254**. Twenty-three related
signals produce at most one probable-cause incident, a 96% reduction from
independent alert presentation. The shared-cooling proof remains bound at
sample 19 versus isolated threshold sample 46, a 27-sample lead.

## Prior-Art Field Report

The actual source, tests, release history and licenses of the strongest
candidates were inspected on 2026-12-19.

| Candidate | What it supplies | Maturity, tests and maintenance | Platform/dependency fit | License | Recommendation |
|---|---|---|---|---|---|
| [Fulcio certificate package](https://github.com/sigstore/fulcio/tree/v1.10.2/pkg/certificate) | Maintained OID constants and DER parsing including `OIDDeploymentEnvironment` and `OIDTokenSubject` | Current immutable `v1.10.2` release; upstream render/parse round-trip and malformed-DER tests | Small imported package behind a development-only Go command; no NAS runtime dependency | Apache-2.0 | **Adopt behind TruePanel interface** |
| [sigstore-go](https://github.com/sigstore/sigstore-go/tree/v1.4.2) | Full bundle verification used indirectly by GitHub CLI | Current immutable `v1.4.2`; active and well tested | Excellent verifier, but its public certificate summary does not yet expose OIDs `.23/.24` | Apache-2.0 | Keep for verification; do not use for the missing claims |
| [GitHub CLI attestation verification](https://cli.github.com/manual/gh_attestation_verify) | Repository, signer, source, predicate, issuer, timestamp and hosted-runner policy | Mature supported CLI with extensive tests | Already present in CI; output is the primary verified claim source | MIT | **Retain as cryptographic verifier** |
| [sigstore-python](https://github.com/sigstore/sigstore-python) | Python bundle verification and GitHub workflow policy | Active and tested | Adds another full verification stack while not shortening the current gap enough | Apache-2.0 | Adapt ideas only |
| [cosign](https://github.com/sigstore/cosign) | Broad Sigstore signing and verification | Mature, active and security-reviewed | Large CLI and transitive surface for two certificate fields | Apache-2.0 | Reject for this narrow oracle |
| OpenSSL `asn1parse` or a hand-written DER parser | Can expose arbitrary extensions | Mature primitive, but application policy and encoding handling become TruePanel-owned | Low dependency weight but high brittleness and maintenance risk | Apache-style / project-specific | **Reject**; reinvents security-sensitive parsing |

### Incorporated shortcut and provenance

The prototype imports `github.com/sigstore/fulcio/pkg/certificate` at immutable
release `v1.10.2`. No Fulcio source was copied or modified. The Go adapter emits
a TruePanel-owned JSON receipt and records the module name, version, Apache-2.0
license, certificate digest, bundle digest, network-call count and authority
denials. `development/interop/go-fulcio-certificate-oracle/THIRD_PARTY_NOTICES.md`
preserves source and license provenance. The dependency can be replaced without
changing the AEGIS policy interface.

### Rejected and failed paths

- Treating successful parsing as signature verification was rejected. The
  parser receipt explicitly says `signature_verified: false`.
- Inferring an empty deployment environment from caller variables was rejected.
  Absence is read from the exact certificate and still grants no authority.
- Storing the bearer OIDC token was rejected. Only its non-secret certificate
  subject claim is retained.
- Hand-decoding ASN.1 in Python or shell was rejected as unnecessary,
  security-sensitive duplication of maintained upstream behavior.
- Adding Fulcio, cosign or sigstore-python to BattleStation runtime was rejected.

### Most promising collaboration

JT should approach the `sigstore-go` and GitHub CLI maintainers about exposing
Fulcio OIDs `.23` and `.24` in the normal verified certificate summary. That
would let TruePanel remove this second parser while preserving the same policy
receipt. No maintainer was contacted during this work.

## Safety and remaining gaps

- Deployment-environment claims verified: **0**.
- Raw token-subject claims verified: **2**.
- Separate builder administrations: **0**.
- Production trust promotions, deployments and hardware actions: **0**.
- This proves certificate context, not job identity, organizational separation,
  protected environments or deployment authorization.
- All behavior is CI, fixture or deterministic simulation only.

The strongest next step is a separate, reviewed experiment using a protected
non-production GitHub environment to prove the positive OID `.23` path without
granting deployment authority, followed later by a separately administered
builder pinned by full commit SHA.
