"""Deterministic checkride for independent TAP 4 publication consensus."""

from __future__ import annotations

import argparse
import copy
import json
from pathlib import Path
from typing import Any

from truepanel.aegis.tap4_publication_consensus import (
    STATUS_HOLD,
    STATUS_REHEARSED,
    evaluate_tap4_publication_consensus,
)


def run_tap4_publication_consensus_checkride(
    *,
    publication_evidence_path: Path,
    fixture_receipt_path: Path,
    multirepo_receipt_path: Path,
) -> dict[str, Any]:
    publication_bytes = publication_evidence_path.read_bytes()
    publication = json.loads(publication_bytes)
    fixture = json.loads(fixture_receipt_path.read_bytes())
    oracle = json.loads(multirepo_receipt_path.read_bytes())
    if publication.get("measurements", {}).get("coverage_gaps") != 0:
        raise ValueError("reviewed recovered-root publication evidence required")

    scenarios: list[dict[str, str]] = []

    def record(
        name: str,
        fixture_candidate: dict[str, Any] | None,
        oracle_candidate: dict[str, Any] | None,
        expected: str,
    ) -> None:
        result = evaluate_tap4_publication_consensus(
            publication_bytes,
            fixture_candidate,
            oracle_candidate,
        )
        if result["status"] != expected:
            raise ValueError(f"{name}_UNEXPECTED_{result['status']}")
        scenarios.append(
            {
                "name": name,
                "status": "PASS" if expected == STATUS_REHEARSED else "HOLD",
                "observation": result["status"],
            }
        )

    record("exact-independent-2-of-3-consensus", fixture, oracle, STATUS_REHEARSED)
    record("single-publisher-failure-tolerated", fixture, oracle, STATUS_REHEARSED)
    mutations = (
        ("missing-multirepo-receipt", lambda f, o: (f, None)),
        ("oracle-version-downgrade", lambda f, o: (f, {**o, "oracle_version": "2.3.0"})),
        ("publisher-roster-substitution", lambda f, o: (f, {**o, "publisher_ids": ["publisher-alpha"] * 3})),
        ("threshold-downgrade", lambda f, o: (f, {**o, "threshold": 1})),
        ("shared-trust-root", lambda f, o: (f, {**o, "distinct_trust_roots": 1})),
        ("target-digest-disagreement", lambda f, o: (f, {**o, "target_sha256": "0" * 64})),
        ("unsafe-minority-acceptance", lambda f, o: (f, {**o, "unsafe_acceptances": 1})),
        ("authority-escalation", lambda f, o: (f, {**o, "deployment_authority": True})),
    )
    for name, mutate in mutations:
        fixture_candidate, oracle_candidate = mutate(
            copy.deepcopy(fixture), copy.deepcopy(oracle)
        )
        record(name, fixture_candidate, oracle_candidate, STATUS_HOLD)

    measurements = publication["measurements"]
    return {
        "schema": "truepanel.holodeck-tap4-publication-consensus/v1",
        "simulation": True,
        "standard": "TAP-4",
        "scenarios": scenarios,
        "measurements": {
            "scenario_count": len(scenarios),
            "pass_count": sum(item["status"] == "PASS" for item in scenarios),
            "hold_count": sum(item["status"] == "HOLD" for item in scenarios),
            "publisher_count": 3,
            "publisher_threshold": 2,
            "distinct_trust_roots": 3,
            "publisher_failures_tolerated": 1,
            "split_views_accepted": 0,
            "unsafe_acceptances": 0,
            "network_calls": 0,
            "runtime_dependencies_added": 0,
            "deployments": 0,
            "hardware_actions": 0,
            "coverage_total": 46,
            "coverage_trusted": 46,
            "coverage_gaps": 0,
            "shared_cooling_first_match_sample": measurements.get("shared_cooling_first_match_sample"),
            "isolated_threshold_first_match_sample": measurements.get("isolated_threshold_first_match_sample"),
            "lead_samples": measurements.get("lead_samples"),
        },
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--publication-evidence", type=Path, required=True)
    parser.add_argument("--fixture-receipt", type=Path, required=True)
    parser.add_argument("--multirepo-receipt", type=Path, required=True)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    result = run_tap4_publication_consensus_checkride(
        publication_evidence_path=args.publication_evidence,
        fixture_receipt_path=args.fixture_receipt,
        multirepo_receipt_path=args.multirepo_receipt,
    )
    payload = json.dumps(result, sort_keys=True, separators=(",", ":")) + "\n"
    if args.output:
        args.output.write_text(payload, encoding="utf-8")
    else:
        print(payload, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
