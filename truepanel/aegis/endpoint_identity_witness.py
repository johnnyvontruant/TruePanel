"""Offline operator, certificate, and time witnesses for AEGIS endpoints."""

from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
from collections.abc import Callable, Mapping, Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Final
from urllib.parse import urlparse

from .ssh_verifier import OpenSshSignatureVerifier

MANIFEST_SCHEMA: Final = "truepanel.aegis-endpoint-identity-manifest/v1"
STATEMENT_SCHEMA: Final = "truepanel.aegis-endpoint-operator-statement/v1"
RESULT_SCHEMA: Final = "truepanel.aegis-endpoint-identity-witness-result/v1"
NAMESPACE: Final = "truepanel-aegis-endpoint-operator-v1@truepanel"
STATUS_WITNESSED: Final = "ENDPOINT_IDENTITY_WITNESSED_REHEARSED"
STATUS_HOLD: Final = "ENDPOINT_IDENTITY_WITNESS_HOLD"
_SHA256 = re.compile(r"[0-9a-f]{64}\Z")
_DENIED: Final = (
    "production_trusted",
    "deployment_authority",
    "runtime_authority",
    "network_mutation_authority",
    "storage_authority",
    "hardware_authority",
)


def canonical(value: Any) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":")).encode("utf-8")


def _time(value: Any) -> datetime | None:
    if not isinstance(value, str) or not value.endswith("Z"):
        return None
    try:
        return datetime.fromisoformat(value[:-1] + "+00:00").astimezone(UTC)
    except ValueError:
        return None


def build_operator_statement(
    manifest: Mapping[str, Any],
    endpoint: Mapping[str, Any],
    certificate_evidence: Mapping[str, Any],
) -> dict[str, Any]:
    """Bind one operator to one exact endpoint and witnessed certificate."""

    return {
        "schema": STATEMENT_SCHEMA,
        "manifest_sha256": hashlib.sha256(canonical(manifest)).hexdigest(),
        "generation": manifest.get("generation"),
        "endpoint_id": endpoint.get("endpoint_id"),
        "operator_id": endpoint.get("operator_id"),
        "operator_key_id": endpoint.get("operator_key_id"),
        "certificate_authority_id": endpoint.get("certificate_authority_id"),
        "uri": endpoint.get("uri"),
        "dns_id": endpoint.get("dns_id"),
        "certificate_sha256": certificate_evidence.get("certificate_sha256"),
        "trust_anchor_sha256": certificate_evidence.get("trust_anchor_sha256"),
        "issued_at": manifest.get("valid_from"),
        "expires_at": manifest.get("expires_at"),
        **{name: False for name in _DENIED},
    }


def build_signature_bundle(
    manifest: Mapping[str, Any], attestations: Sequence[Mapping[str, Any]]
) -> bytes:
    """Create the exact digest-only bundle countersigned by the time witness."""

    return canonical(
        {
            "schema": "truepanel.aegis-endpoint-signature-bundle/v1",
            "manifest_sha256": hashlib.sha256(canonical(manifest)).hexdigest(),
            "signatures": sorted(
                (
                    {
                        "endpoint_id": item.get("endpoint_id"),
                        "statement_sha256": hashlib.sha256(
                            canonical(item.get("statement"))
                        ).hexdigest(),
                        "signature_sha256": hashlib.sha256(
                            str(item.get("signature", "")).encode("ascii", "strict")
                        ).hexdigest(),
                    }
                    for item in attestations
                ),
                key=lambda item: str(item["endpoint_id"]),
            ),
        }
    )


class OpenSslEndpointCertificateVerifier:
    """Verify exact offline TLS certificates against endpoint-scoped roots."""

    def __init__(
        self,
        trust_anchor_paths: Mapping[str, str | Path],
        *,
        executable: str = "/usr/bin/openssl",
        timeout: float = 5.0,
    ) -> None:
        self.trust_anchor_paths = {
            key: Path(value) for key, value in trust_anchor_paths.items()
        }
        self.executable = executable
        self.timeout = float(timeout)

    def _der(self, payload: bytes) -> bytes:
        if not payload or len(payload) > 256 * 1024:
            raise ValueError("EndpointCertificateSizeInvalid")
        result = subprocess.run(
            [self.executable, "x509", "-inform", "PEM", "-outform", "DER"],
            input=payload,
            capture_output=True,
            timeout=self.timeout,
            check=False,
        )
        if result.returncode != 0 or not result.stdout:
            raise ValueError("EndpointCertificateDerInvalid")
        return result.stdout

    def __call__(
        self, endpoint_id: str, hostname: str, certificate_pem: bytes
    ) -> dict[str, Any]:
        result: dict[str, Any] = {
            "verified": False,
            "profile": "RFC9525_DNS_ID_PKIX",
            "certificate_sha256": None,
            "trust_anchor_sha256": None,
            "errors": [],
        }
        descriptors: list[int] = []
        try:
            if (
                endpoint_id not in self.trust_anchor_paths
                or not hostname
                or not isinstance(certificate_pem, bytes)
                or not certificate_pem
                or not Path(self.executable).is_absolute()
            ):
                raise ValueError("EndpointCertificateInputInvalid")
            anchor = OpenSshSignatureVerifier._snapshot(
                self.trust_anchor_paths[endpoint_id], maximum=256 * 1024
            )
            certificate_fd = OpenSshSignatureVerifier._memfd(
                "truepanel-endpoint-certificate", certificate_pem
            )
            anchor_fd = OpenSshSignatureVerifier._memfd(
                "truepanel-endpoint-ca", anchor
            )
            descriptors.extend((certificate_fd, anchor_fd))
            verified = subprocess.run(
                [
                    self.executable,
                    "verify",
                    "-CAfile",
                    f"/proc/self/fd/{anchor_fd}",
                    "-purpose",
                    "sslserver",
                    "-verify_hostname",
                    hostname,
                    f"/proc/self/fd/{certificate_fd}",
                ],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=self.timeout,
                check=False,
                pass_fds=(certificate_fd, anchor_fd),
            )
            if verified.returncode != 0:
                raise ValueError("EndpointCertificateVerificationFailed")
            names = subprocess.run(
                [
                    self.executable,
                    "x509",
                    "-in",
                    f"/proc/self/fd/{certificate_fd}",
                    "-noout",
                    "-ext",
                    "subjectAltName",
                ],
                capture_output=True,
                text=True,
                timeout=self.timeout,
                check=False,
                pass_fds=(certificate_fd,),
            )
            presented_dns_ids = {
                item.strip()[4:]
                for line in names.stdout.splitlines()
                for item in line.split(",")
                if item.strip().startswith("DNS:")
            }
            if names.returncode != 0 or hostname not in presented_dns_ids:
                raise ValueError("EndpointCertificateDnsIdMismatch")
            certificate_der = self._der(certificate_pem)
            anchor_der = self._der(anchor)
            result.update(
                {
                    "verified": True,
                    "certificate_sha256": hashlib.sha256(certificate_der).hexdigest(),
                    "trust_anchor_sha256": hashlib.sha256(anchor_der).hexdigest(),
                }
            )
        except (OSError, subprocess.SubprocessError, UnicodeError, ValueError) as error:
            result["errors"].append(str(error) or error.__class__.__name__)
        finally:
            for descriptor in descriptors:
                os.close(descriptor)
        return result


def evaluate_endpoint_identity_witness(
    manifest: Mapping[str, Any],
    inventory_bytes: bytes,
    attestations: Sequence[Mapping[str, Any]],
    certificates: Mapping[str, bytes],
    signature_verifier: Callable[[str, bytes, str], bool],
    certificate_verifier: Callable[[str, str, bytes], Mapping[str, Any]],
    timestamp_token: bytes | None,
    timestamp_verifier: Callable[[bytes, bytes], Mapping[str, Any]] | None,
    *,
    now_utc: str,
) -> dict[str, Any]:
    """Fail closed unless all operators, TLS identities, and time agree."""

    errors: list[str] = []
    endpoints = manifest.get("endpoints")
    if manifest.get("schema") != MANIFEST_SCHEMA:
        errors.append("EndpointIdentityManifestSchemaMismatch")
    if not isinstance(inventory_bytes, bytes) or not inventory_bytes:
        errors.append("EndpointInventoryBytesRequired")
    inventory_sha256 = hashlib.sha256(inventory_bytes).hexdigest()
    if manifest.get("inventory_sha256") != inventory_sha256:
        errors.append("EndpointInventoryDigestMismatch")
    if not isinstance(endpoints, list) or len(endpoints) != 3:
        endpoints = []
        errors.append("ExactlyThreeEndpointIdentitiesRequired")
    if manifest.get("governance_fixture") is not True:
        errors.append("EndpointIdentityFixtureDisclosureRequired")
    if manifest.get("production_validated") is not False:
        errors.append("EndpointIdentityProductionValidationForbidden")
    if not isinstance(manifest.get("generation"), int) or manifest.get("generation", 0) < 1:
        errors.append("EndpointIdentityGenerationInvalid")
    if not isinstance(manifest.get("timestamp_witness_id"), str) or not manifest.get(
        "timestamp_witness_id"
    ):
        errors.append("EndpointIdentityTimestampWitnessMissing")
    if any(manifest.get(name) is not False for name in _DENIED):
        errors.append("EndpointIdentityManifestAuthorityEscalation")
    now, valid_from, expires = (
        _time(now_utc),
        _time(manifest.get("valid_from")),
        _time(manifest.get("expires_at")),
    )
    if now is None or valid_from is None or expires is None or not valid_from <= now <= expires:
        errors.append("EndpointIdentityManifestOutsideValidity")

    for field in (
        "endpoint_id",
        "operator_id",
        "operator_key_id",
        "certificate_authority_id",
        "uri",
        "dns_id",
    ):
        values = [item.get(field) for item in endpoints if isinstance(item, Mapping)]
        if len(values) != 3 or any(not isinstance(value, str) or not value for value in values):
            errors.append(f"EndpointIdentity{field.title().replace('_', '')}Missing")
        elif len(set(values)) != 3:
            errors.append(f"EndpointIdentity{field.title().replace('_', '')}NotIndependent")

    expected = {
        item.get("endpoint_id"): item for item in endpoints if isinstance(item, Mapping)
    }
    for endpoint in expected.values():
        uri = urlparse(str(endpoint.get("uri", "")))
        if uri.scheme != "https" or uri.hostname != endpoint.get("dns_id"):
            errors.append("EndpointIdentityHttpsDnsBindingInvalid")
    supplied = {
        item.get("endpoint_id"): item
        for item in attestations
        if isinstance(item, Mapping)
    }
    if len(attestations) != 3 or set(supplied) != set(expected):
        errors.append("EndpointOperatorAttestationRosterMismatch")

    evidence: list[dict[str, Any]] = []
    verified_signatures = 0
    verified_certificates = 0
    certificate_roots: set[str] = set()
    certificate_digests: set[str] = set()
    for endpoint_id in sorted(expected):
        endpoint = expected[endpoint_id]
        attestation = supplied.get(endpoint_id, {})
        statement = attestation.get("statement")
        signature = attestation.get("signature")
        hostname = urlparse(str(endpoint.get("uri", ""))).hostname
        statement_ok = False
        if isinstance(statement, Mapping):
            certificate_claim = {
                "certificate_sha256": statement.get("certificate_sha256"),
                "trust_anchor_sha256": statement.get("trust_anchor_sha256"),
            }
            statement_ok = statement == build_operator_statement(
                manifest, endpoint, certificate_claim
            )
        if not statement_ok:
            errors.append("EndpointOperatorStatementMismatch")
        signature_ok = False
        if statement_ok and isinstance(signature, str):
            try:
                signature_ok = signature_verifier(
                    str(endpoint.get("operator_key_id")), canonical(statement), signature
                )
            except (OSError, RuntimeError, TypeError, ValueError):
                signature_ok = False
        if not signature_ok:
            errors.append("EndpointOperatorSignatureInvalid")
        else:
            verified_signatures += 1

        certificate_result: Mapping[str, Any] = {}
        certificate = certificates.get(endpoint_id)
        if hostname != endpoint.get("dns_id"):
            errors.append("EndpointReferenceDnsIdMismatch")
        elif not isinstance(certificate, bytes):
            errors.append("EndpointCertificateMissing")
        else:
            try:
                candidate = certificate_verifier(endpoint_id, hostname or "", certificate)
                certificate_result = candidate if isinstance(candidate, Mapping) else {}
            except (OSError, RuntimeError, TypeError, ValueError):
                certificate_result = {}
        certificate_ok = (
            certificate_result.get("verified") is True
            and certificate_result.get("profile") == "RFC9525_DNS_ID_PKIX"
            and isinstance(statement, Mapping)
            and statement.get("certificate_sha256")
            == certificate_result.get("certificate_sha256")
            and statement.get("trust_anchor_sha256")
            == certificate_result.get("trust_anchor_sha256")
            and _SHA256.fullmatch(str(statement.get("certificate_sha256", "")))
            and _SHA256.fullmatch(str(statement.get("trust_anchor_sha256", "")))
        )
        if not certificate_ok:
            errors.append("EndpointCertificateIdentityInvalid")
        else:
            verified_certificates += 1
            certificate_digests.add(str(statement.get("certificate_sha256")))
            certificate_roots.add(str(statement.get("trust_anchor_sha256")))
        evidence.append(
            {
                "endpoint_id": endpoint_id,
                "operator_signature_verified": signature_ok,
                "certificate_identity_verified": certificate_ok,
                "dns_id": endpoint.get("dns_id"),
                "certificate_profile": certificate_result.get("profile"),
            }
        )

    if len(certificate_digests) != 3:
        errors.append("EndpointCertificatesNotIndependent")
    if len(certificate_roots) != 3:
        errors.append("EndpointCertificateRootsNotIndependent")

    timestamp: Mapping[str, Any] = {}
    bundle = b""
    try:
        bundle = build_signature_bundle(manifest, attestations)
    except (UnicodeError, ValueError):
        errors.append("EndpointSignatureBundleInvalid")
    if timestamp_token is None:
        errors.append("EndpointTimestampWitnessRequired")
    elif not bundle or timestamp_verifier is None:
        errors.append("EndpointTimestampVerifierUnavailable")
    else:
        try:
            candidate = timestamp_verifier(bundle, timestamp_token)
            timestamp = candidate if isinstance(candidate, Mapping) else {}
        except (OSError, RuntimeError, TypeError, ValueError):
            timestamp = {}
        if (
            timestamp.get("verified") is not True
            or timestamp.get("profile") != "RFC3161"
            or timestamp.get("hash_algorithm") != "sha256"
            or not isinstance(timestamp.get("policy_oid"), str)
        ):
            errors.append("EndpointTimestampWitnessInvalid")
        witnessed = _time(timestamp.get("gen_time_utc"))
        if witnessed is None or valid_from is None or expires is None or not valid_from <= witnessed <= expires:
            errors.append("EndpointTimestampOutsideManifestValidity")

    errors = list(dict.fromkeys(errors))
    if errors:
        status = STATUS_HOLD
        governance_errors = {
            "EndpointIdentityManifestSchemaMismatch",
            "EndpointInventoryBytesRequired",
            "EndpointInventoryDigestMismatch",
            "ExactlyThreeEndpointIdentitiesRequired",
            "EndpointIdentityFixtureDisclosureRequired",
            "EndpointIdentityProductionValidationForbidden",
            "EndpointIdentityManifestAuthorityEscalation",
            "EndpointIdentityManifestOutsideValidity",
        }
        if governance_errors.intersection(errors) or any(
            error.startswith("EndpointIdentity") for error in errors
        ):
            cause, confidence = "endpoint_identity_governance_failure", 0.99
        elif any("Signature" in error or "Operator" in error for error in errors):
            cause, confidence = "endpoint_operator_attestation_failure", 0.99
        elif any("Certificate" in error or "DnsId" in error for error in errors):
            cause, confidence = "endpoint_certificate_identity_failure", 0.99
        elif any("Timestamp" in error for error in errors):
            cause, confidence = "endpoint_time_witness_failure", 0.98
        else:
            cause, confidence = "endpoint_identity_governance_failure", 0.99
    else:
        status = STATUS_WITNESSED
        cause, confidence = "endpoint_identity_witnesses_consistent", 1.0
    safest_action = {
        "endpoint_certificate_identity_failure": "Quarantine the endpoint identity and reconcile its DNS-ID, certificate, and scoped trust root.",
        "endpoint_operator_attestation_failure": "Obtain a fresh signature from the governed endpoint operator; do not infer ownership from reachability.",
        "endpoint_time_witness_failure": "Obtain a valid independent RFC 3161 witness over the exact signature bundle.",
        "endpoint_identity_governance_failure": "Correct the signed manifest and independence contract before retrying.",
        "endpoint_identity_witnesses_consistent": "Preserve the witnessed bundle and continue read-only staging verification.",
    }[cause]
    return {
        "schema": RESULT_SCHEMA,
        "status": status,
        "errors": errors,
        "incident": {
            "likely_cause": cause,
            "confidence": confidence,
            "supporting_evidence": evidence,
            "related_signal_count": len(evidence),
            "correlated_incident_count": 0 if status == STATUS_WITNESSED else 1,
        },
        "verified_operator_signatures": verified_signatures,
        "verified_certificate_identities": verified_certificates,
        "independent_certificate_roots": len(certificate_roots),
        "timestamp_witness_verified": status == STATUS_WITNESSED,
        "safest_next_action": safest_action,
        "verification_path_rehearsed": status == STATUS_WITNESSED,
        "black_box_frame": {
            "privacy": "sanitized",
            "manifest_sha256": hashlib.sha256(canonical(manifest)).hexdigest(),
            "incident_cause": cause,
            "operator_signatures_verified": verified_signatures,
            "certificate_identities_verified": verified_certificates,
            "timestamp_witness_verified": timestamp.get("verified") is True,
        },
        **{name: False for name in _DENIED},
    }


__all__ = [
    "MANIFEST_SCHEMA",
    "NAMESPACE",
    "OpenSslEndpointCertificateVerifier",
    "STATUS_HOLD",
    "STATUS_WITNESSED",
    "build_operator_statement",
    "build_signature_bundle",
    "canonical",
    "evaluate_endpoint_identity_witness",
]
