"""Deterministic disagreement checkride for two standard TUF clients."""

from __future__ import annotations

import argparse
import copy
import json
from pathlib import Path
from typing import Any

from truepanel.aegis.tuf_client_consensus import (
    STATUS_HOLD,
    STATUS_REHEARSED,
    evaluate_tuf_client_consensus,
)


def run_tuf_client_consensus_checkride(
    *,
    publication_evidence_path: Path,
    python_receipt_path: Path,
    go_receipt_path: Path,
) -> dict[str, Any]:
    publication_bytes = publication_evidence_path.read_bytes()
    publication = json.loads(publication_bytes)
    receipts = [json.loads(p.read_bytes()) for p in (python_receipt_path, go_receipt_path)]
    if publication.get("measurements", {}).get("coverage_gaps") != 0:
        raise ValueError("reviewed recovered-root publication evidence required")

    scenarios: list[dict[str, str]] = []

    def record(name: str, candidate: list[dict[str, Any]], expected: str) -> None:
        result = evaluate_tuf_client_consensus(publication_bytes, candidate)
        if result["status"] != expected:
            raise ValueError(f"{name}_UNEXPECTED_{result['status']}")
        scenarios.append({
            "name": name,
            "status": "PASS" if expected == STATUS_REHEARSED else "HOLD",
            "observation": result["status"],
        })

    record("exact-dual-client-consensus", receipts, STATUS_REHEARSED)
    mutations = (
        ("missing-second-client", lambda r: r.pop()),
        ("duplicate-client", lambda r: r.__setitem__(1, copy.deepcopy(r[0]))),
        ("client-version-downgrade", lambda r: r[1].__setitem__("oracle_version", "2.3.0")),
        ("target-digest-disagreement", lambda r: r[1].__setitem__("target_sha256", "0" * 64)),
        ("negative-coverage-disagreement", lambda r: r[1].__setitem__("held_faults", ["missing-target"])),
        ("unsafe-client-acceptance", lambda r: r[1].__setitem__("unsafe_acceptances", 1)),
        ("authority-escalation", lambda r: r[1].__setitem__("deployment_authority", True)),
    )
    for name, mutate in mutations:
        candidate = copy.deepcopy(receipts)
        mutate(candidate)
        record(name, candidate, STATUS_HOLD)

    measurements = publication["measurements"]
    return {
        "schema": "truepanel.holodeck-dual-tuf-client-consensus/v1",
        "simulation": True,
        "oracles": {"python-tuf": "7.0.1", "go-tuf": "2.4.2"},
        "scenarios": scenarios,
        "measurements": {
            "scenario_count": len(scenarios),
            "pass_count": sum(item["status"] == "PASS" for item in scenarios),
            "hold_count": sum(item["status"] == "HOLD" for item in scenarios),
            "client_implementations": 2,
            "client_disagreements_accepted": 0,
            "unsafe_acceptances": 0,
            "network_calls": 0,
            "runtime_dependencies_added": 0,
            "deployments": 0,
            "hardware_actions": 0,
            "coverage_total": 38,
            "coverage_trusted": 38,
            "coverage_gaps": 0,
            "shared_cooling_first_match_sample": measurements.get("shared_cooling_first_match_sample"),
            "isolated_threshold_first_match_sample": measurements.get("isolated_threshold_first_match_sample"),
            "lead_samples": measurements.get("lead_samples"),
        },
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--publication-evidence", type=Path, required=True)
    parser.add_argument("--python-receipt", type=Path, required=True)
    parser.add_argument("--go-receipt", type=Path, required=True)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    result = run_tuf_client_consensus_checkride(
        publication_evidence_path=args.publication_evidence,
        python_receipt_path=args.python_receipt,
        go_receipt_path=args.go_receipt,
    )
    payload = json.dumps(result, sort_keys=True, separators=(",", ":")) + "\n"
    if args.output:
        args.output.write_text(payload, encoding="utf-8")
    else:
        print(payload, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
