# AEGIS endpoint identity witness

## Outcome

This follow-up closes the simulation gap between a declared three-endpoint
inventory and evidence that three different operators actually control three
different TLS identities. Each endpoint now has a canonical operator statement,
a purpose-specific OpenSSH SSHSIG, an RFC 9525 DNS-ID/PKIX certificate check
against an endpoint-scoped root, and one RFC 3161 timestamp over the exact
three-signature bundle. A successful rehearsal grants no network, deployment,
runtime, storage, hardware, or production-trust authority.

HoloDeck generates temporary keys, roots, leaf certificates, signatures, and a
timestamp authority inside one isolated directory. It preserves only sanitized
verdicts and digests. The 12-scenario matrix has one complete PASS and eleven
fail-closed HOLD paths covering missing, corrupt, or substituted operator
attestations; certificate and root substitution; missing, corrupt, or foreign
time witnesses; inventory substitution; manifest expiry; and authority
escalation.

The Recovery Coverage Matrix advances from 58/58 to 70/70. Three endpoint
identity signals produce at most one operator-facing incident, retaining the
67% alert reduction and every contributing verdict. The original shared-cooling
proof remains at sample 19 versus isolated thresholds at sample 46, a 27-sample
lead.

## Architecture

The signed object is a TruePanel-owned canonical statement. It binds the exact
manifest digest, endpoint and operator identities, workflow-scoped operator key,
URI and independently selected DNS-ID, exact certificate and trust-anchor
digests, validity window, and all authority denials. The SSHSIG namespace
prevents a signature from another AEGIS workflow being replayed as endpoint
ownership evidence.

`OpenSslEndpointCertificateVerifier` snapshots an endpoint-scoped trust anchor,
passes certificate and root through memory-backed file descriptors, performs
PKIX server-purpose and hostname verification, requires an exact DNS SAN, and
computes the DER certificate/root digests. It never opens a socket or reads the
system trust store. The existing RFC 3161 adapter verifies a timestamp over the
exact digest-only signature bundle against a separately scoped timestamp root.

Mission Control exposes a single likely cause with confidence, the three
operator/certificate signals, the safest next action, witnessed verification
state, and the remaining staging/production gaps. Black Box retains a sanitized
frame for every scenario without certificates, signatures, keys, host paths, or
credentials.

## Prior-Art Field Report

Actual specifications, implementation source, documentation, and tests were
reviewed on 2026-12-03.

| Candidate | What it teaches or supplies | Maturity, fit, dependency and security posture | License / obligation | Build versus adopt |
|---|---|---|---|---|
| [RFC 9525](https://www.rfc-editor.org/rfc/rfc9525.html) | Construct reference identities independently, use DNS-ID SANs, and never treat Common Name as service identity | Current IETF service-identity standard and exact fit; no package | IETF standard; cite it | **Adopt the identity semantics.** |
| [OpenSSL verification options](https://docs.openssl.org/master/man1/openssl-verification-options/) and [`verify.c`](https://github.com/openssl/openssl/blob/master/apps/verify.c) | Explicit CA files, server-purpose validation, hostname checks, and the actual `X509_verify_cert` command path | Mature, already installed and already isolated behind TruePanel subprocess adapters; no new runtime package | Apache-2.0 executable; no source copied | **Adopt installed behavior behind a new TruePanel interface.** |
| [OpenSSH SSHSIG protocol](https://github.com/openssh/openssh-portable/blob/master/PROTOCOL.sshsig) and [`ssh-keygen.c`](https://github.com/openssh/openssh-portable/blob/master/ssh-keygen.c) | Detached signatures and a mandatory namespace that prevents cross-protocol interpretation | Audited, maintained, already hardened by TruePanel, minimal dependency weight | BSD-family/permissive OpenSSH terms; installed executable only | **Reuse the existing verifier.** This is the largest verified shortcut. |
| [Sigstore bundle](https://docs.sigstore.dev/about/bundle/), [timestamps](https://docs.sigstore.dev/cosign/verifying/timestamps/), and [TrustedRoot proto](https://github.com/sigstore/protobuf-specs/blob/main/protos/sigstore_trustroot.proto) | Package signature, certificate, timestamp, authority operator, and offline verification material together | Strong portable future format; adopting protobuf, Fulcio/Rekor, network services, and trust-root lifecycle is excessive for this offline gate | Apache-2.0; notices required if code/spec artifacts are redistributed | **Adapt bundle layering and named authority metadata; defer integration.** |
| [Notary Project trust policy](https://github.com/notaryproject/specifications/blob/main/specs/trust-store-trust-policy.md) | Fail closed when no policy applies; select named CA/TSA stores; require trusted identity and timestamp verification | Mature CNCF-aligned policy model, but OCI/JWS/COSE scope is larger than this endpoint manifest | CNCF Community Specification License / Apache-2.0 software; no schema copied | **Adapt named, purpose-scoped trust stores.** |
| [SPIFFE trust-domain bundle](https://spiffe.io/docs/latest/spiffe-specs/spiffe_trust_domain_and_bundle/) and [federation](https://spiffe.io/docs/latest/spiffe-specs/spiffe_federation/) | Preserve the configured trust-domain-to-bundle binding and avoid pooling roots across operators | Excellent model for future separately operated services; SPIRE agents/control plane would be disproportionate now | Apache-2.0 specifications/software | **Adapt domain-scoped roots; do not install SPIRE.** |
| [RFC 10049 Roughtime](https://www.rfc-editor.org/rfc/rfc10049.html) | Cryptographically attributable rough time and evidence of a time server's misbehavior | Newly published Experimental RFC and promising diversity signal, but synchronization is not proof that this signature bundle existed | IETF standard; no code copied | **Architectural inspiration only. Keep RFC 3161 for proof-of-existence.** |
| [Smallstep `step-ca`](https://github.com/smallstep/certificates) | ACME, short-lived certificates, automated renewal, OIDC and cloud identity provisioners | Mature Apache-2.0 CA, but adds an online service, database, key custody, enrollment, and operational attack surface | Apache-2.0 | **Candidate staging PKI, not embedded code.** |
| [Cert Spotter](https://github.com/SSLMate/certspotter) | Adversarial Certificate Transparency monitoring, authorization lists, expiry and unexpected-issuance alerts | Maintained and directly valuable once public staging names exist; Go daemon/network state is unnecessary for an offline fixture | MPL-2.0; file-level copyleft if code is modified/distributed | **Future external monitor; no code reuse.** |

## Adopted and adapted work

No new third-party library, service, schema, key, credential, or runtime network
path was incorporated. The implementation reuses the repository's hardened
OpenSSH and OpenSSL RFC 3161 adapters and adds a replaceable TruePanel certificate
interface around the installed OpenSSL executable. RFC 9525 service identity,
Sigstore verification-material layering, Notary's named stores, and SPIFFE's
domain-to-root binding were adapted as design rules. All manifest, statement,
receipt, correlation, HoloDeck, UI, and test code is TruePanel-owned.

## Rejected candidates and failed approaches

- Treating three URLs or successful TLS handshakes as operator independence was
  rejected. Each operator must authenticate the exact endpoint statement.
- Pooling all certificate roots was rejected because one operator's root could
  validate another operator's endpoint. Roots remain endpoint scoped.
- Common Name fallback was rejected; the rehearsal requires an exact DNS SAN.
- Pinning only a leaf digest was rejected because it would omit chain and
  reference-identity verification.
- Trusting signer-asserted time, NTP/NTS time, or Roughtime synchronization as
  proof-of-existence was rejected. RFC 3161 covers the exact signature bundle.
- Sigstore, SPIRE, Notation, step-ca, and Cert Spotter were not installed because
  their services, state, network, and identity lifecycles are not needed to prove
  this bounded offline policy.
- Live DNS, TLS, ACME, CT-log, endpoint, or TSA acquisition was rejected at the
  simulation-only boundary.
- Allowing two operator attestations to stand in for all three was rejected. The
  2-of-3 content-availability rule does not weaken the identity inventory.

## Collaboration opportunity

The strongest outreach opportunity for JT is a small interoperability corpus for
the OpenSSL/OpenSSH and TUF communities: three operator statements, three scoped
PKIX roots, exact RFC 9525 DNS-IDs, one RFC 3161 bundle timestamp, and negative
cross-root/cross-operator cases. Cert Spotter or Sigstore maintainers could also
advise how to represent future CT and portable verification material without
turning TruePanel into a certificate authority. No maintainer was contacted and
nothing was posted.

## Safety and remaining gaps

All keys, certificates, signatures, and timestamp material are temporary
HoloDeck fixtures. No DNS lookup, socket, HTTP request, TLS connection, ACME
challenge, CT-log query, credential, system trust-store change, service, host,
pool, disk, boot task, fan, LCD, LED, or network device was touched. Production
trust and every operational authority remain false.

The remaining gates are real legal/operator identities, independent key custody,
three public or private staging DNS names, governed CA/TSA trust-root lifecycle,
certificate revocation and CT monitoring, externally sourced timestamps, and a
read-only record/replay capture from separately operated staging endpoints. The
strongest next step is to define a signed staging commissioning dossier and
admit externally supplied certificate/CT/time evidence through the existing
bounded import path. Live commissioning remains a separate approval gate.
