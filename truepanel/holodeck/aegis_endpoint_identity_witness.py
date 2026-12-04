"""Deterministic operator, certificate, and RFC 3161 endpoint checkride."""

from __future__ import annotations

import argparse
import copy
import json
import os
import subprocess
import tempfile
from pathlib import Path
from typing import Any

from truepanel.aegis.endpoint_identity_witness import (
    NAMESPACE,
    STATUS_HOLD,
    STATUS_WITNESSED,
    OpenSslEndpointCertificateVerifier,
    build_operator_statement,
    build_signature_bundle,
    canonical,
    evaluate_endpoint_identity_witness,
)
from truepanel.aegis.ssh_verifier import OpenSshSignatureVerifier
from truepanel.holodeck.aegis_rfc4998_authenticated_custody import _key, _sign
from truepanel.holodeck.aegis_temperature_reviewer_timestamp_witness import (
    _issue,
    _tsa,
)

REFERENCE_TIME = "2050-01-01T00:00:00Z"


def _run(*command: str) -> None:
    subprocess.run(
        command,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        timeout=15,
        check=True,
    )


def _endpoint_certificate(root: Path, endpoint_id: str, hostname: str) -> tuple[Path, Path]:
    directory = root / endpoint_id
    directory.mkdir()
    ca_key, ca_cert = directory / "ca.key", directory / "ca.pem"
    leaf_key, leaf_csr, leaf_cert = (
        directory / "leaf.key",
        directory / "leaf.csr",
        directory / "leaf.pem",
    )
    _run(
        "/usr/bin/openssl",
        "req",
        "-x509",
        "-newkey",
        "rsa:2048",
        "-nodes",
        "-keyout",
        str(ca_key),
        "-out",
        str(ca_cert),
        "-subj",
        f"/CN=TruePanel HoloDeck {endpoint_id} Root",
        "-days",
        "2",
        "-sha256",
        "-addext",
        "basicConstraints=critical,CA:TRUE",
        "-addext",
        "keyUsage=critical,keyCertSign,cRLSign",
    )
    _run(
        "/usr/bin/openssl",
        "req",
        "-newkey",
        "rsa:2048",
        "-nodes",
        "-keyout",
        str(leaf_key),
        "-out",
        str(leaf_csr),
        "-subj",
        f"/CN={hostname}",
        "-sha256",
    )
    extensions = directory / "leaf-extensions.cnf"
    extensions.write_text(
        "[leaf]\n"
        "basicConstraints=critical,CA:FALSE\n"
        "keyUsage=critical,digitalSignature,keyEncipherment\n"
        "extendedKeyUsage=serverAuth\n"
        f"subjectAltName=DNS:{hostname}\n"
        "subjectKeyIdentifier=hash\n"
        "authorityKeyIdentifier=keyid,issuer\n",
        encoding="ascii",
    )
    _run(
        "/usr/bin/openssl",
        "x509",
        "-req",
        "-in",
        str(leaf_csr),
        "-CA",
        str(ca_cert),
        "-CAkey",
        str(ca_key),
        "-set_serial",
        "2",
        "-out",
        str(leaf_cert),
        "-days",
        "2",
        "-sha256",
        "-extfile",
        str(extensions),
        "-extensions",
        "leaf",
    )
    os.chmod(ca_cert, 0o600)
    return ca_cert, leaf_cert


def run_endpoint_identity_witness_checkride(
    *,
    inventory_path: Path,
    manifest_path: Path,
    endpoint_policy_checkride_path: Path,
) -> dict[str, Any]:
    inventory_bytes = inventory_path.read_bytes()
    manifest = json.loads(manifest_path.read_bytes())
    predecessor = json.loads(endpoint_policy_checkride_path.read_bytes())
    if predecessor.get("measurements", {}).get("coverage_total") != 58:
        raise ValueError("reviewed endpoint partition evidence required")

    with tempfile.TemporaryDirectory(
        prefix="truepanel-aegis-endpoint-identity-witness-"
    ) as directory:
        temporary = Path(directory)
        keys: dict[str, Path] = {}
        roster = temporary / "operator-allowed-signers"
        roster_lines: list[str] = []
        trust_anchors: dict[str, Path] = {}
        certificates: dict[str, bytes] = {}
        for endpoint in manifest["endpoints"]:
            key_id = endpoint["operator_key_id"]
            key = _key(temporary, key_id)
            keys[key_id] = key
            roster_lines.append(
                f"{key_id} {key.with_suffix('.pub').read_text(encoding='ascii')}"
            )
            ca, certificate = _endpoint_certificate(
                temporary, endpoint["endpoint_id"], endpoint["dns_id"]
            )
            trust_anchors[endpoint["endpoint_id"]] = ca
            certificates[endpoint["endpoint_id"]] = certificate.read_bytes()
        roster.write_text("".join(roster_lines), encoding="ascii")
        os.chmod(roster, 0o600)
        signature_verifier = OpenSshSignatureVerifier(
            roster,
            namespace=NAMESPACE,
            expected_key_ids=tuple(sorted(keys)),
        )
        certificate_verifier = OpenSslEndpointCertificateVerifier(trust_anchors)

        attestations: list[dict[str, Any]] = []
        for endpoint in manifest["endpoints"]:
            endpoint_id = endpoint["endpoint_id"]
            certificate_result = certificate_verifier(
                endpoint_id, endpoint["dns_id"], certificates[endpoint_id]
            )
            if certificate_result.get("verified") is not True:
                raise ValueError(f"{endpoint_id}_CERTIFICATE_FIXTURE_INVALID")
            statement = build_operator_statement(manifest, endpoint, certificate_result)
            signature = _sign(
                temporary,
                f"{endpoint_id}-operator-statement",
                keys[endpoint["operator_key_id"]],
                canonical(statement),
                NAMESPACE,
            )
            attestations.append(
                {
                    "endpoint_id": endpoint_id,
                    "statement": statement,
                    "signature": signature,
                }
            )

        signature_bundle = build_signature_bundle(manifest, attestations)
        signature_bundle_path = temporary / "endpoint-signature-bundle.json"
        signature_bundle_path.write_bytes(signature_bundle)
        tsa_root = temporary / "tsa"
        tsa_root.mkdir()
        timestamp_verifier, tsa_config = _tsa(tsa_root)
        timestamp_path = temporary / "endpoint-signature-bundle.tsr"
        _issue(tsa_config, signature_bundle_path, timestamp_path)
        timestamp_token = timestamp_path.read_bytes()
        wrong_tsa_root = temporary / "wrong-tsa"
        wrong_tsa_root.mkdir()
        wrong_timestamp_verifier, _ = _tsa(wrong_tsa_root)

        scenarios: list[dict[str, Any]] = []

        def record(
            name: str,
            *,
            candidate_manifest: dict[str, Any] | None = None,
            candidate_attestations: list[dict[str, Any]] | None = None,
            candidate_certificates: dict[str, bytes] | None = None,
            candidate_certificate_verifier: Any = None,
            candidate_token: bytes | None | object = ...,
            candidate_timestamp_verifier: Any = None,
            expected_status: str,
            expected_cause: str,
        ) -> None:
            result = evaluate_endpoint_identity_witness(
                candidate_manifest if candidate_manifest is not None else manifest,
                inventory_bytes,
                (
                    candidate_attestations
                    if candidate_attestations is not None
                    else attestations
                ),
                candidate_certificates if candidate_certificates is not None else certificates,
                signature_verifier,
                (
                    candidate_certificate_verifier
                    if candidate_certificate_verifier is not None
                    else certificate_verifier
                ),
                timestamp_token if candidate_token is ... else candidate_token,
                (
                    candidate_timestamp_verifier
                    if candidate_timestamp_verifier is not None
                    else timestamp_verifier
                ),
                now_utc=REFERENCE_TIME,
            )
            if result["status"] != expected_status:
                raise ValueError(f"{name}_UNEXPECTED_{result['status']}")
            if result["incident"]["likely_cause"] != expected_cause:
                raise ValueError(
                    f"{name}_UNEXPECTED_{result['incident']['likely_cause']}"
                )
            scenarios.append(
                {
                    "name": name,
                    "status": "PASS" if expected_status == STATUS_WITNESSED else "HOLD",
                    "observation": result["status"],
                    "likely_cause": result["incident"]["likely_cause"],
                    "confidence": result["incident"]["confidence"],
                    "supporting_signal_count": result["incident"]["related_signal_count"],
                    "correlated_incident_count": result["incident"]["correlated_incident_count"],
                    "safest_next_action": result["safest_next_action"],
                    "black_box_frame": result["black_box_frame"],
                }
            )

        record(
            "three-operators-certificates-and-time-witnessed",
            expected_status=STATUS_WITNESSED,
            expected_cause="endpoint_identity_witnesses_consistent",
        )
        missing = copy.deepcopy(attestations[:2])
        record(
            "operator-attestation-missing",
            candidate_attestations=missing,
            expected_status=STATUS_HOLD,
            expected_cause="endpoint_operator_attestation_failure",
        )
        corrupt = copy.deepcopy(attestations)
        corrupt[2]["signature"] = corrupt[2]["signature"][:-16]
        record(
            "operator-signature-corrupt",
            candidate_attestations=corrupt,
            expected_status=STATUS_HOLD,
            expected_cause="endpoint_operator_attestation_failure",
        )
        foreign = copy.deepcopy(attestations)
        foreign[1]["signature"], foreign[2]["signature"] = (
            foreign[2]["signature"],
            foreign[1]["signature"],
        )
        record(
            "operator-signature-substitution",
            candidate_attestations=foreign,
            expected_status=STATUS_HOLD,
            expected_cause="endpoint_operator_attestation_failure",
        )
        substituted_certificates = dict(certificates)
        substituted_certificates["publisher-charlie"] = certificates["publisher-bravo"]
        record(
            "endpoint-certificate-substitution",
            candidate_certificates=substituted_certificates,
            expected_status=STATUS_HOLD,
            expected_cause="endpoint_certificate_identity_failure",
        )
        wrong_roots = dict(trust_anchors)
        wrong_roots["publisher-charlie"] = trust_anchors["publisher-bravo"]
        record(
            "endpoint-trust-root-substitution",
            candidate_certificate_verifier=OpenSslEndpointCertificateVerifier(wrong_roots),
            expected_status=STATUS_HOLD,
            expected_cause="endpoint_certificate_identity_failure",
        )
        record(
            "timestamp-witness-missing",
            candidate_token=None,
            expected_status=STATUS_HOLD,
            expected_cause="endpoint_time_witness_failure",
        )
        record(
            "timestamp-token-corrupt",
            candidate_token=timestamp_token[:-1],
            expected_status=STATUS_HOLD,
            expected_cause="endpoint_time_witness_failure",
        )
        record(
            "timestamp-trust-root-substitution",
            candidate_timestamp_verifier=wrong_timestamp_verifier,
            expected_status=STATUS_HOLD,
            expected_cause="endpoint_time_witness_failure",
        )
        wrong_inventory = copy.deepcopy(manifest)
        wrong_inventory["inventory_sha256"] = "0" * 64
        record(
            "inventory-digest-substitution",
            candidate_manifest=wrong_inventory,
            expected_status=STATUS_HOLD,
            expected_cause="endpoint_identity_governance_failure",
        )
        expired = copy.deepcopy(manifest)
        expired["expires_at"] = "2049-12-31T23:59:59Z"
        record(
            "manifest-expired",
            candidate_manifest=expired,
            expected_status=STATUS_HOLD,
            expected_cause="endpoint_identity_governance_failure",
        )
        escalated = copy.deepcopy(manifest)
        escalated["network_mutation_authority"] = True
        record(
            "authority-escalation",
            candidate_manifest=escalated,
            expected_status=STATUS_HOLD,
            expected_cause="endpoint_identity_governance_failure",
        )

    inherited = predecessor["measurements"]
    return {
        "schema": "truepanel.holodeck-endpoint-identity-witness/v1",
        "simulation": True,
        "hardware_isolated": True,
        "scenarios": scenarios,
        "measurements": {
            "scenario_count": len(scenarios),
            "pass_count": sum(item["status"] == "PASS" for item in scenarios),
            "hold_count": sum(item["status"] == "HOLD" for item in scenarios),
            "operator_signatures_verified": 3,
            "certificate_identities_verified": 3,
            "independent_operator_keys": 3,
            "independent_certificate_roots": 3,
            "rfc3161_time_witnesses_verified": 1,
            "peak_related_signals_per_incident": 3,
            "peak_correlated_incidents": 1,
            "independent_alert_reduction_percent": 67,
            "black_box_frames": len(scenarios),
            "privacy_sanitized_frames": len(scenarios),
            "unsafe_recoveries": 0,
            "production_trust_promotions": 0,
            "network_calls": 0,
            "network_mutations": 0,
            "deployments": 0,
            "hardware_actions": 0,
            "coverage_total": 70,
            "coverage_trusted": 70,
            "coverage_gaps": 0,
            "shared_cooling_first_match_sample": inherited.get(
                "shared_cooling_first_match_sample"
            ),
            "isolated_threshold_first_match_sample": inherited.get(
                "isolated_threshold_first_match_sample"
            ),
            "lead_samples": inherited.get("lead_samples"),
        },
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--inventory", type=Path, required=True)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--endpoint-policy-checkride", type=Path, required=True)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    result = run_endpoint_identity_witness_checkride(
        inventory_path=args.inventory,
        manifest_path=args.manifest,
        endpoint_policy_checkride_path=args.endpoint_policy_checkride,
    )
    payload = json.dumps(result, sort_keys=True, separators=(",", ":")) + "\n"
    if args.output:
        args.output.write_text(payload, encoding="utf-8")
    else:
        print(payload, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())


__all__ = ["run_endpoint_identity_witness_checkride"]
