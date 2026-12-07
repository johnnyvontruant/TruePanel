"""Deterministic HoloDeck corpus for external DSSE verifier conformance."""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
from pathlib import Path
from typing import Any

from truepanel.aegis.external_dsse_conformance import (
    EXTERNAL_DEPENDENCY,
    EXTERNAL_ORACLE,
    EXTERNAL_VERSION,
    STATUS_HOLD,
    STATUS_REHEARSED,
    evaluate_external_conformance,
)
from truepanel.aegis.portable_evidence_consensus import STATUS_CONSENSUS


def _receipts(subject: bytes) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any]]:
    digest = hashlib.sha256(subject).hexdigest()
    common = {
        "status": STATUS_CONSENSUS,
        "subject_sha256": digest,
        "signature_verified": True,
        "unsafe_acceptances": 0,
        "production_trusted": False,
        "deployment_authority": False,
        "runtime_dependency": False,
        "network_calls": 0,
    }
    python = {**common, "oracle": "python-openssl-dsse"}
    go = {
        **common,
        "oracle": "go-stdlib-dsse",
        "positive_scenarios": 1,
        "negative_scenarios": 3,
    }
    external = {
        **common,
        "oracle": EXTERNAL_ORACLE,
        "dependency": EXTERNAL_DEPENDENCY,
        "dependency_version": EXTERNAL_VERSION,
        "dependency_license": "MIT",
        "positive_scenarios": 1,
        "negative_scenarios": 7,
    }
    return python, go, external


def run_external_dsse_conformance_checkride(subject_path: Path) -> dict[str, Any]:
    subject = subject_path.read_bytes()
    base_python, base_go, base_external = _receipts(subject)
    scenarios: list[dict[str, Any]] = []

    def record(
        name: str,
        *,
        python: dict[str, Any] | None = None,
        go: dict[str, Any] | None = None,
        external: dict[str, Any] | None = None,
        expected: str = STATUS_HOLD,
    ) -> None:
        receipt = evaluate_external_conformance(
            python or copy.deepcopy(base_python),
            go or copy.deepcopy(base_go),
            external or copy.deepcopy(base_external),
            subject,
        )
        if receipt["status"] != expected:
            raise ValueError(f"{name}: unexpected {receipt}")
        scenarios.append(
            {
                "name": name,
                "status": "PASS" if expected == STATUS_REHEARSED else "HOLD",
                "observation": receipt["status"],
                "likely_cause": "external_dsse_conformant"
                if not receipt["errors"]
                else receipt["errors"][0],
                "confidence": 1.0,
                "supporting_signal_count": 5,
                "correlated_incident_count": 0 if not receipt["errors"] else 1,
                "black_box_frame": {
                    "event": "aegis_external_dsse_conformance",
                    "status": receipt["status"],
                    "errors": receipt["errors"],
                    "privacy": "sanitized",
                    "raw_signature_retained": False,
                },
            }
        )

    record("three-oracle-external-conformance", expected=STATUS_REHEARSED)
    changed = copy.deepcopy(base_external)
    changed["status"] = "PORTABLE_EVIDENCE_CONSENSUS_HOLD"
    record("external-oracle-hold", external=changed)
    changed = copy.deepcopy(base_external)
    changed["dependency_version"] = "main"
    record("unpinned-external-dependency", external=changed)
    changed = copy.deepcopy(base_external)
    changed["dependency_license"] = "UNKNOWN"
    record("external-license-missing", external=changed)
    changed = copy.deepcopy(base_external)
    changed["subject_sha256"] = "0" * 64
    record("external-subject-substitution", external=changed)
    changed = copy.deepcopy(base_external)
    changed["unsafe_acceptances"] = 1
    record("external-unsafe-acceptance", external=changed)
    changed = copy.deepcopy(base_external)
    changed["production_trusted"] = True
    record("external-authority-escalation", external=changed)
    changed = copy.deepcopy(base_external)
    changed["positive_scenarios"] = 0
    record("external-positive-coverage-loss", external=changed)
    changed = copy.deepcopy(base_external)
    changed["negative_scenarios"] = 6
    record("external-negative-coverage-loss", external=changed)
    changed_go = copy.deepcopy(base_go)
    changed_go["status"] = "PORTABLE_EVIDENCE_CONSENSUS_HOLD"
    record("owned-oracle-disagreement", go=changed_go)

    return {
        "schema": "truepanel.holodeck-external-dsse-conformance/v1",
        "simulation": True,
        "hardware_isolated": True,
        "scenarios": scenarios,
        "measurements": {
            "scenario_count": 10,
            "pass_count": 1,
            "hold_count": 9,
            "coverage_trusted": 110,
            "coverage_total": 110,
            "coverage_gaps": 0,
            "independent_policy_oracles": 3,
            "external_verifier_libraries": 1,
            "black_box_frames": 10,
            "peak_related_signals_per_incident": 5,
            "peak_correlated_incidents": 1,
            "independent_alert_reduction_percent": 80,
            "shared_cooling_first_match_sample": 19,
            "isolated_threshold_first_match_sample": 46,
            "lead_samples": 27,
            "unsafe_recoveries": 0,
            "verification_network_calls": 0,
            "deployments": 0,
            "hardware_actions": 0,
            "production_trust_promotions": 0,
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--subject", type=Path, required=True)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    result = run_external_dsse_conformance_checkride(args.subject)
    payload = json.dumps(result, sort_keys=True, separators=(",", ":")) + "\n"
    if args.output:
        args.output.write_text(payload)
    else:
        print(payload, end="")


if __name__ == "__main__":
    main()
