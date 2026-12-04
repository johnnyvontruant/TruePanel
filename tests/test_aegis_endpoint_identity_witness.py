from __future__ import annotations

import copy
import json
from pathlib import Path

from truepanel.aegis.endpoint_identity_witness import (
    STATUS_HOLD,
    STATUS_WITNESSED,
    build_operator_statement,
    evaluate_endpoint_identity_witness,
)
from truepanel.holodeck.aegis_endpoint_identity_witness import (
    REFERENCE_TIME,
    run_endpoint_identity_witness_checkride,
)

ROOT = Path(__file__).resolve().parents[1]
INVENTORY = ROOT / "docs/evidence/aegis-endpoint-inventory-v1.json"
MANIFEST = ROOT / "docs/evidence/aegis-endpoint-identity-manifest-v1.json"
PREDECESSOR = ROOT / "docs/evidence/aegis-endpoint-partition-policy-checkride-v1.json"
CHECKRIDE = ROOT / "docs/evidence/aegis-endpoint-identity-witness-checkride-v1.json"


def _json(path: Path) -> dict:
    return json.loads(path.read_bytes())


def _materials():
    manifest = _json(MANIFEST)
    attestations = []
    certificates = {}
    results = {}
    for index, endpoint in enumerate(manifest["endpoints"], start=1):
        endpoint_id = endpoint["endpoint_id"]
        evidence = {
            "verified": True,
            "profile": "RFC9525_DNS_ID_PKIX",
            "certificate_sha256": f"{index:064x}",
            "trust_anchor_sha256": f"{index + 10:064x}",
        }
        statement = build_operator_statement(manifest, endpoint, evidence)
        signature = f"fixture-signature-{index}"
        attestations.append(
            {
                "endpoint_id": endpoint_id,
                "statement": statement,
                "signature": signature,
            }
        )
        certificates[endpoint_id] = f"certificate-{index}".encode()
        results[endpoint_id] = evidence

    def signature_verifier(key_id: str, statement: bytes, signature: str) -> bool:
        return key_id.startswith("endpoint-operator-") and signature.startswith(
            "fixture-signature-"
        )

    def certificate_verifier(endpoint_id: str, hostname: str, certificate: bytes):
        assert hostname.endswith(".publisher.aegis.invalid")
        assert certificate.startswith(b"certificate-")
        return results[endpoint_id]

    def timestamp_verifier(bundle: bytes, token: bytes):
        return {
            "verified": token == b"timestamp-token" and bool(bundle),
            "profile": "RFC3161",
            "policy_oid": "1.3.6.1.4.1.55555.1",
            "gen_time_utc": REFERENCE_TIME,
            "hash_algorithm": "sha256",
        }

    return (
        manifest,
        attestations,
        certificates,
        signature_verifier,
        certificate_verifier,
        timestamp_verifier,
    )


def _evaluate(**changes):
    (
        manifest,
        attestations,
        certificates,
        signature_verifier,
        certificate_verifier,
        timestamp_verifier,
    ) = _materials()
    return evaluate_endpoint_identity_witness(
        changes.get("manifest", manifest),
        INVENTORY.read_bytes(),
        changes.get("attestations", attestations),
        changes.get("certificates", certificates),
        changes.get("signature_verifier", signature_verifier),
        changes.get("certificate_verifier", certificate_verifier),
        changes.get("timestamp_token", b"timestamp-token"),
        changes.get("timestamp_verifier", timestamp_verifier),
        now_utc=REFERENCE_TIME,
    )


def test_exact_operator_certificate_and_time_witnesses_pass_without_authority():
    result = _evaluate()
    assert result["status"] == STATUS_WITNESSED
    assert result["verified_operator_signatures"] == 3
    assert result["verified_certificate_identities"] == 3
    assert result["independent_certificate_roots"] == 3
    assert result["timestamp_witness_verified"] is True
    assert result["incident"]["correlated_incident_count"] == 0
    assert result["black_box_frame"]["privacy"] == "sanitized"
    assert result["production_trusted"] is False
    assert result["deployment_authority"] is False
    assert result["network_mutation_authority"] is False
    assert result["hardware_authority"] is False


def test_operator_certificate_timestamp_and_governance_faults_correlate_and_hold():
    materials = _materials()
    attestations = copy.deepcopy(materials[1])
    attestations[2]["signature"] = "invalid"
    operator = _evaluate(
        attestations=attestations,
        signature_verifier=lambda key, statement, signature: signature != "invalid",
    )
    assert operator["status"] == STATUS_HOLD
    assert operator["incident"]["likely_cause"] == "endpoint_operator_attestation_failure"
    assert operator["incident"]["correlated_incident_count"] == 1

    def reject_charlie(endpoint_id: str, hostname: str, certificate: bytes):
        result = dict(materials[4](endpoint_id, hostname, certificate))
        if endpoint_id == "publisher-charlie":
            result["verified"] = False
        return result

    certificate = _evaluate(certificate_verifier=reject_charlie)
    assert certificate["status"] == STATUS_HOLD
    assert certificate["incident"]["likely_cause"] == "endpoint_certificate_identity_failure"

    timestamp = _evaluate(timestamp_token=None)
    assert timestamp["status"] == STATUS_HOLD
    assert timestamp["incident"]["likely_cause"] == "endpoint_time_witness_failure"

    manifest = copy.deepcopy(materials[0])
    manifest["deployment_authority"] = True
    governance = _evaluate(manifest=manifest)
    assert governance["status"] == STATUS_HOLD
    assert governance["incident"]["likely_cause"] == "endpoint_identity_governance_failure"


def test_reviewed_checkride_is_deterministic_and_preserves_cooling_measurement():
    result = run_endpoint_identity_witness_checkride(
        inventory_path=INVENTORY,
        manifest_path=MANIFEST,
        endpoint_policy_checkride_path=PREDECESSOR,
    )
    assert result == _json(CHECKRIDE)
    measurements = result["measurements"]
    assert measurements["scenario_count"] == 12
    assert measurements["pass_count"] == 1
    assert measurements["hold_count"] == 11
    assert measurements["coverage_total"] == 70
    assert measurements["coverage_gaps"] == 0
    assert measurements["independent_alert_reduction_percent"] == 67
    assert measurements["black_box_frames"] == 12
    assert measurements["lead_samples"] == 27
    assert measurements["unsafe_recoveries"] == 0
    assert measurements["network_calls"] == 0


def test_mobile_ci_and_prior_art_contracts():
    source = (ROOT / "truepanel/web/static/reliability-view.js").read_text()
    workflow = (ROOT / ".github/workflows/ci.yml").read_text()
    report = (ROOT / "docs/AEGIS_ENDPOINT_IDENTITY_WITNESS.md").read_text()
    assert "Endpoint Identity Witness" in source
    assert "3 OPERATORS · 3 TLS ROOTS · 1 RFC 3161 WITNESS" in source
    assert "70 / 70 COVERED" in source
    assert "Likely cause on HOLD: operator, certificate, or time witness mismatch" in source
    assert "@media(max-width:760px)" in source
    assert "endpoint-identity-witness:" in workflow
    assert "needs: endpoint-partition-policy" in workflow
    for item in (
        "RFC 9525",
        "OpenSSL",
        "Sigstore",
        "Notary Project",
        "SPIFFE",
        "Roughtime",
    ):
        assert item in report
