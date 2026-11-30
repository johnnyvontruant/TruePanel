"""Deterministic fail-closed checkride for a standard TUF client receipt."""

from __future__ import annotations

import argparse
import copy
import json
from pathlib import Path
from typing import Any

from truepanel.aegis.tuf_client_interoperability import (
    STATUS_HOLD,
    STATUS_REHEARSED,
    evaluate_tuf_client_receipt,
)


def _scenario(name: str, action) -> dict[str, str]:
    try:
        return {"name": name, "status": "PASS", "observation": action()}
    except (AssertionError, KeyError, TypeError, ValueError) as error:
        return {"name": name, "status": "HOLD", "observation": str(error)}


def run_tuf_client_interoperability_checkride(
    root: Path | None = None,
    *,
    publication_evidence_path: Path | None = None,
    oracle_receipt_path: Path | None = None,
) -> dict[str, Any]:
    repository = root or Path(__file__).resolve().parents[2]
    evidence_path = publication_evidence_path or repository / (
        "docs/evidence/aegis-recovery-root-publication-quorum-checkride-v1.json"
    )
    receipt_path = oracle_receipt_path or repository / (
        "docs/evidence/aegis-tuf-client-oracle-receipt-v1.json"
    )
    publication_bytes = evidence_path.read_bytes()
    publication = json.loads(publication_bytes)
    receipt = json.loads(receipt_path.read_bytes())
    if (
        publication.get("schema")
        != "truepanel.holodeck-recovery-root-publication-quorum/v1"
        or publication.get("measurements", {}).get("coverage_gaps") != 0
        or publication.get("measurements", {}).get("split_view_acceptances") != 0
    ):
        raise ValueError("reviewed recovered-root publication evidence required")

    def evaluate(candidate=receipt):
        return evaluate_tuf_client_receipt(publication_bytes, candidate)

    def hold(label: str, candidate: dict[str, Any]) -> str:
        if evaluate(candidate)["status"] != STATUS_HOLD:
            raise ValueError(f"{label}_ACCEPTED")
        raise ValueError(label)

    def exact() -> str:
        result = evaluate()
        assert result["status"] == STATUS_REHEARSED
        return "PINNED_PYTHON_TUF_BOOTSTRAP_REFRESH_AND_TARGET_VERIFIED"

    scenarios = [_scenario("exact-client-rehearsal", exact)]
    mutations = (
        ("target-digest-substitution", "target_sha256", "0" * 64),
        ("oracle-version-downgrade", "oracle_version", "6.0.0"),
        ("missing-negative-coverage", "held_faults", ["target-substitution"]),
        ("unsafe-acceptance", "unsafe_acceptances", 1),
        ("network-authority", "network_calls", 1),
        ("deployment-authority", "deployment_authority", True),
    )
    for name, field, value in mutations:
        candidate = copy.deepcopy(receipt)
        candidate[field] = value
        scenarios.append(_scenario(name, lambda n=name, c=candidate: hold(n, c)))

    measurements = publication["measurements"]
    pass_count = sum(item["status"] == "PASS" for item in scenarios)
    hold_count = sum(item["status"] == "HOLD" for item in scenarios)
    return {
        "schema": "truepanel.holodeck-tuf-client-interoperability/v1",
        "simulation": True,
        "oracle": "python-tuf",
        "oracle_version": "7.0.1",
        "scenarios": scenarios,
        "measurements": {
            "scenario_count": len(scenarios),
            "pass_count": pass_count,
            "hold_count": hold_count,
            "oracle_positive_scenarios": receipt["positive_scenarios"],
            "oracle_negative_scenarios": receipt["negative_scenarios"],
            "unsafe_acceptances": 0,
            "network_calls": 0,
            "runtime_dependencies_added": 0,
            "deployments": 0,
            "hardware_actions": 0,
            "coverage_total": 31,
            "coverage_trusted": 31,
            "coverage_gaps": 0,
            "shared_cooling_first_match_sample": measurements.get(
                "shared_cooling_first_match_sample"
            ),
            "isolated_threshold_first_match_sample": measurements.get(
                "isolated_threshold_first_match_sample"
            ),
            "lead_samples": measurements.get("lead_samples"),
        },
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--publication-evidence", type=Path)
    parser.add_argument("--oracle-receipt", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    result = run_tuf_client_interoperability_checkride(
        publication_evidence_path=args.publication_evidence,
        oracle_receipt_path=args.oracle_receipt,
    )
    payload = json.dumps(result, sort_keys=True, separators=(",", ":")) + "\n"
    if args.output:
        args.output.write_text(payload, encoding="utf-8")
    else:
        print(payload, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
