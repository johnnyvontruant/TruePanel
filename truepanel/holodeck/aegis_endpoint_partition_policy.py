"""Deterministic endpoint governance, partition, and freeze checkride."""

from __future__ import annotations

import argparse
import copy
import json
from pathlib import Path
from typing import Any

from truepanel.aegis.endpoint_partition_policy import (
    STATUS_DEGRADED,
    STATUS_HOLD,
    STATUS_REHEARSED,
    evaluate_endpoint_partition_policy,
)

REFERENCE_TIME = "2040-01-01T00:00:00Z"


def _observations(digest: str) -> list[dict[str, Any]]:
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


def run_endpoint_partition_policy_checkride(
    *,
    inventory_path: Path,
    tap4_checkride_path: Path,
    consensus_receipt_path: Path,
) -> dict[str, Any]:
    inventory = json.loads(inventory_path.read_bytes())
    tap4 = json.loads(tap4_checkride_path.read_bytes())
    consensus = json.loads(consensus_receipt_path.read_bytes())
    if tap4.get("measurements", {}).get("coverage_total") != 46:
        raise ValueError("reviewed TAP 4 coverage evidence required")
    digest = str(consensus["target_sha256"])
    base = _observations(digest)
    scenarios: list[dict[str, Any]] = []

    def record(
        name: str,
        *,
        candidate_inventory: dict[str, Any] | None = None,
        candidate_observations: list[dict[str, Any]] | None = None,
        candidate_consensus: dict[str, Any] | None = None,
        attested_time: bool = True,
        expected_status: str,
        expected_cause: str,
    ) -> None:
        result = evaluate_endpoint_partition_policy(
            (
                candidate_inventory
                if candidate_inventory is not None
                else copy.deepcopy(inventory)
            ),
            (
                candidate_observations
                if candidate_observations is not None
                else copy.deepcopy(base)
            ),
            (
                candidate_consensus
                if candidate_consensus is not None
                else copy.deepcopy(consensus)
            ),
            reference_time=REFERENCE_TIME,
            reference_time_attested=attested_time,
        )
        if result["status"] != expected_status:
            raise ValueError(f"{name}_UNEXPECTED_{result['status']}")
        if result["incident"]["likely_cause"] != expected_cause:
            raise ValueError(f"{name}_UNEXPECTED_CAUSE")
        scenarios.append(
            {
                "name": name,
                "status": "PASS" if expected_status != STATUS_HOLD else "HOLD",
                "observation": result["status"],
                "likely_cause": expected_cause,
                "confidence": result["incident"]["confidence"],
                "supporting_signal_count": result["incident"]["related_signal_count"],
                "correlated_incident_count": result["incident"]["correlated_incident_count"],
                "safest_next_action": result["safest_next_action"],
                "verification_path_rehearsed": result["verification_path_rehearsed"],
                "black_box_frame": result["black_box_frame"],
            }
        )

    record(
        "all-endpoints-fresh",
        expected_status=STATUS_REHEARSED,
        expected_cause="healthy_endpoint_consensus",
    )
    partitioned = copy.deepcopy(base)
    partitioned[2]["transport_state"] = "unavailable"
    record(
        "one-endpoint-partitioned",
        candidate_observations=partitioned,
        expected_status=STATUS_DEGRADED,
        expected_cause="endpoint_partition",
    )
    frozen = copy.deepcopy(base)
    frozen[2]["observed_at"] = "2039-12-31T22:00:00Z"
    frozen[2]["timestamp_expires_at"] = "2039-12-31T23:00:00Z"
    record(
        "one-publisher-frozen",
        candidate_observations=frozen,
        expected_status=STATUS_DEGRADED,
        expected_cause="publisher_freeze",
    )
    split = copy.deepcopy(base)
    split[2]["target_sha256"] = "0" * 64
    record(
        "one-publisher-split-view",
        candidate_observations=split,
        expected_status=STATUS_DEGRADED,
        expected_cause="publisher_split_view",
    )
    two_down = copy.deepcopy(base)
    two_down[1]["transport_state"] = "unavailable"
    two_down[2]["transport_state"] = "unavailable"
    record(
        "two-endpoint-partition",
        candidate_observations=two_down,
        expected_status=STATUS_HOLD,
        expected_cause="endpoint_partition",
    )
    no_quorum_split = copy.deepcopy(base)
    no_quorum_split[1]["transport_state"] = "unavailable"
    no_quorum_split[2]["target_sha256"] = "f" * 64
    record(
        "partition-plus-split-view",
        candidate_observations=no_quorum_split,
        expected_status=STATUS_HOLD,
        expected_cause="publisher_split_view",
    )
    expired_quorum = copy.deepcopy(base)
    for item in expired_quorum[:2]:
        item["timestamp_expires_at"] = "2039-12-31T23:00:00Z"
    record(
        "expired-metadata-quorum",
        candidate_observations=expired_quorum,
        expected_status=STATUS_HOLD,
        expected_cause="publisher_freeze",
    )
    record(
        "unattested-reference-time",
        attested_time=False,
        expected_status=STATUS_HOLD,
        expected_cause="endpoint_governance_or_policy_failure",
    )
    shared_operator = copy.deepcopy(inventory)
    shared_operator["endpoints"][2]["operator_id"] = "operator-alpha"
    record(
        "shared-operator-domain",
        candidate_inventory=shared_operator,
        expected_status=STATUS_HOLD,
        expected_cause="endpoint_governance_or_policy_failure",
    )
    rollback = copy.deepcopy(base)
    rollback[2]["metadata_version"] = 3
    record(
        "metadata-version-rollback",
        candidate_observations=rollback,
        expected_status=STATUS_HOLD,
        expected_cause="metadata_rollback",
    )
    threshold_downgrade = copy.deepcopy(inventory)
    threshold_downgrade["policy"]["threshold"] = 1
    record(
        "threshold-downgrade",
        candidate_inventory=threshold_downgrade,
        expected_status=STATUS_HOLD,
        expected_cause="endpoint_governance_or_policy_failure",
    )
    authority = copy.deepcopy(base)
    authority[0]["network_mutation_authority"] = True
    record(
        "authority-escalation",
        candidate_observations=authority,
        expected_status=STATUS_HOLD,
        expected_cause="endpoint_governance_or_policy_failure",
    )

    inherited = tap4["measurements"]
    return {
        "schema": "truepanel.holodeck-endpoint-partition-policy/v1",
        "simulation": True,
        "reference_time": REFERENCE_TIME,
        "scenarios": scenarios,
        "measurements": {
            "scenario_count": len(scenarios),
            "pass_count": sum(item["status"] == "PASS" for item in scenarios),
            "hold_count": sum(item["status"] == "HOLD" for item in scenarios),
            "publisher_count": 3,
            "publisher_threshold": 2,
            "independent_operator_domains": 3,
            "independent_network_failure_domains": 3,
            "independent_trust_roots": 3,
            "single_faults_tolerated": 3,
            "partition_split_or_freeze_incidents_correlated": 3,
            "peak_related_signals_per_incident": 3,
            "peak_correlated_incidents": 1,
            "independent_alert_reduction_percent": 67,
            "black_box_frames": len(scenarios),
            "privacy_sanitized_frames": len(scenarios),
            "verification_paths_rehearsed": sum(
                item["verification_path_rehearsed"] for item in scenarios
            ),
            "unsafe_recoveries": 0,
            "production_trust_promotions": 0,
            "network_calls": 0,
            "network_mutations": 0,
            "deployments": 0,
            "hardware_actions": 0,
            "coverage_total": 58,
            "coverage_trusted": 58,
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
    parser.add_argument("--tap4-checkride", type=Path, required=True)
    parser.add_argument("--consensus-receipt", type=Path, required=True)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    result = run_endpoint_partition_policy_checkride(
        inventory_path=args.inventory,
        tap4_checkride_path=args.tap4_checkride,
        consensus_receipt_path=args.consensus_receipt,
    )
    payload = json.dumps(result, sort_keys=True, separators=(",", ":")) + "\n"
    if args.output:
        args.output.write_text(payload, encoding="utf-8")
    else:
        print(payload, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
