from __future__ import annotations

import json
from pathlib import Path

from truepanel.aegis.endpoint_partition_policy import (
    STATUS_DEGRADED,
    STATUS_HOLD,
    evaluate_endpoint_partition_policy,
)
from truepanel.holodeck.aegis_endpoint_partition_policy import (
    REFERENCE_TIME,
    run_endpoint_partition_policy_checkride,
)

ROOT = Path(__file__).resolve().parents[1]
INVENTORY = ROOT / "docs/evidence/aegis-endpoint-inventory-v1.json"
TAP4 = ROOT / "docs/evidence/aegis-tap4-publication-consensus-checkride-v1.json"
CONSENSUS = ROOT / "docs/evidence/aegis-go-tuf-multirepo-oracle-receipt-v1.json"
CHECKRIDE = ROOT / "docs/evidence/aegis-endpoint-partition-policy-checkride-v1.json"


def _json(path: Path) -> dict:
    return json.loads(path.read_bytes())


def _observations() -> list[dict]:
    digest = _json(CONSENSUS)["target_sha256"]
    return [
        {
            "endpoint_id": endpoint_id,
            "transport_state": "available",
            "metadata_version": 4,
            "observed_at": "2039-12-31T23:59:00Z",
            "timestamp_expires_at": "2040-01-02T00:00:00Z",
            "target_sha256": digest,
            "deployment_authority": False,
            "network_mutation_authority": False,
            "hardware_authority": False,
        }
        for endpoint_id in ("publisher-alpha", "publisher-bravo", "publisher-charlie")
    ]


def test_one_partition_is_correlated_without_threshold_downgrade():
    observations = _observations()
    observations[2]["transport_state"] = "unavailable"
    result = evaluate_endpoint_partition_policy(
        _json(INVENTORY), observations, _json(CONSENSUS), reference_time=REFERENCE_TIME
    )
    assert result["status"] == STATUS_DEGRADED
    assert result["publisher_threshold"] == 2
    assert result["fresh_matching_publishers"] == ["publisher-alpha", "publisher-bravo"]
    assert result["incident"]["likely_cause"] == "endpoint_partition"
    assert result["incident"]["confidence"] == 0.96
    assert result["incident"]["related_signal_count"] == 3
    assert result["incident"]["correlated_incident_count"] == 1
    assert result["black_box_frame"]["privacy"] == "sanitized"
    assert result["network_mutation_authority"] is False
    assert result["production_trusted"] is False


def test_freeze_split_and_insufficient_quorum_are_evidence_backed():
    observations = _observations()
    observations[2]["timestamp_expires_at"] = "2039-12-31T23:00:00Z"
    frozen = evaluate_endpoint_partition_policy(
        _json(INVENTORY), observations, _json(CONSENSUS), reference_time=REFERENCE_TIME
    )
    assert frozen["status"] == STATUS_DEGRADED
    assert frozen["incident"]["likely_cause"] == "publisher_freeze"
    assert frozen["incident"]["supporting_evidence"][2]["timestamp_expired"] is True

    observations = _observations()
    observations[1]["transport_state"] = "unavailable"
    observations[2]["target_sha256"] = "f" * 64
    split = evaluate_endpoint_partition_policy(
        _json(INVENTORY), observations, _json(CONSENSUS), reference_time=REFERENCE_TIME
    )
    assert split["status"] == STATUS_HOLD
    assert split["incident"]["likely_cause"] == "publisher_split_view"
    assert "FreshIndependentQuorumRequired" in split["errors"]


def test_governance_time_rollback_and_authority_contracts_fail_closed():
    inventory = _json(INVENTORY)
    inventory["endpoints"][2]["operator_id"] = "operator-alpha"
    shared = evaluate_endpoint_partition_policy(
        inventory, _observations(), _json(CONSENSUS), reference_time=REFERENCE_TIME
    )
    assert shared["status"] == STATUS_HOLD
    assert "EndpointOperatorIdNotIndependent" in shared["errors"]

    invalid_root = _json(INVENTORY)
    invalid_root["endpoints"][2]["trust_root_sha256"] = "z" * 64
    invalid = evaluate_endpoint_partition_policy(
        invalid_root, _observations(), _json(CONSENSUS), reference_time=REFERENCE_TIME
    )
    assert invalid["status"] == STATUS_HOLD
    assert "EndpointTrustRootDigestInvalid" in invalid["errors"]

    rollback = _observations()
    rollback[2]["metadata_version"] = 3
    result = evaluate_endpoint_partition_policy(
        _json(INVENTORY), rollback, _json(CONSENSUS), reference_time=REFERENCE_TIME
    )
    assert result["status"] == STATUS_HOLD
    assert result["incident"]["likely_cause"] == "metadata_rollback"

    authority = _observations()
    authority[0]["deployment_authority"] = True
    result = evaluate_endpoint_partition_policy(
        _json(INVENTORY), authority, _json(CONSENSUS), reference_time=REFERENCE_TIME
    )
    assert result["status"] == STATUS_HOLD
    assert "EndpointAuthorityEscalation" in result["errors"]

    unattested = evaluate_endpoint_partition_policy(
        _json(INVENTORY),
        _observations(),
        _json(CONSENSUS),
        reference_time=REFERENCE_TIME,
        reference_time_attested=False,
    )
    assert unattested["status"] == STATUS_HOLD
    assert "AttestedReferenceTimeRequired" in unattested["errors"]


def test_reviewed_checkride_is_deterministic_and_preserves_cooling_proof():
    result = run_endpoint_partition_policy_checkride(
        inventory_path=INVENTORY,
        tap4_checkride_path=TAP4,
        consensus_receipt_path=CONSENSUS,
    )
    assert result == _json(CHECKRIDE)
    measurements = result["measurements"]
    assert measurements["scenario_count"] == 12
    assert measurements["pass_count"] == 4
    assert measurements["hold_count"] == 8
    assert measurements["coverage_total"] == 58
    assert measurements["coverage_gaps"] == 0
    assert measurements["independent_alert_reduction_percent"] == 67
    assert measurements["black_box_frames"] == 12
    assert measurements["unsafe_recoveries"] == 0
    assert measurements["lead_samples"] == 27


def test_mobile_ci_and_prior_art_contracts():
    source = (ROOT / "truepanel/web/static/reliability-view.js").read_text()
    workflow = (ROOT / ".github/workflows/ci.yml").read_text()
    report = (ROOT / "docs/AEGIS_ENDPOINT_PARTITION_POLICY.md").read_text()
    assert "Endpoint Partition &amp; Freeze Policy" in source
    assert "2 / 3 FRESH INDEPENDENT ENDPOINTS" in source
    assert "58 / 58 COVERED" in source
    assert "Likely cause: endpoint partition" in source
    assert "@media(max-width:760px)" in source
    assert "endpoint-partition-policy:" in workflow
    assert "needs: tap4-publication-consensus" in workflow
    for item in ("TUF", "Uptane", "Toxiproxy", "Alertmanager", "Chaos Mesh", "in-toto"):
        assert item in report
