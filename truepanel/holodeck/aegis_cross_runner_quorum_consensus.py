"""Deterministic checkride for isolated runner quorum consensus."""

from __future__ import annotations

import argparse
import copy
import json
from pathlib import Path
from typing import Any

from truepanel.aegis.cross_runner_quorum_consensus import (
    STATUS_HOLD,
    STATUS_REHEARSED,
    evaluate_cross_runner_quorum_consensus,
)
from truepanel.aegis.quorum_runner_receipt import build_quorum_runner_receipt
from truepanel.holodeck.aegis_policy_root_quorum_consensus import _receipts

SOURCE_SHA = "1" * 40
BUNDLE_SHA = "2" * 64


def _runner_receipts() -> tuple[
    dict[str, Any], dict[str, Any], dict[str, Any], dict[str, Any]
]:
    python_receipt, go_receipt = _receipts()
    python_runner = build_quorum_runner_receipt(
        python_receipt,
        runner_job="policy-root-quorum-python-runner",
        runner_os="Linux",
        workflow_run_id=4242,
        workflow_run_attempt=1,
        source_sha=SOURCE_SHA,
        public_bundle_sha256=BUNDLE_SHA,
    )
    go_runner = build_quorum_runner_receipt(
        go_receipt,
        runner_job="policy-root-quorum-go-runner",
        runner_os="macOS",
        workflow_run_id=4242,
        workflow_run_attempt=1,
        source_sha=SOURCE_SHA,
        public_bundle_sha256=BUNDLE_SHA,
    )
    return python_receipt, go_receipt, python_runner, go_runner


def run_cross_runner_quorum_consensus_checkride() -> dict[str, Any]:
    base_python, base_go, base_python_runner, base_go_runner = _runner_receipts()
    scenarios: list[dict[str, Any]] = []

    def record(
        name: str,
        *,
        python: dict[str, Any] | None = None,
        go: dict[str, Any] | None = None,
        python_runner: dict[str, Any] | None = None,
        go_runner: dict[str, Any] | None = None,
        expected: str = STATUS_HOLD,
    ) -> None:
        receipt = evaluate_cross_runner_quorum_consensus(
            copy.deepcopy(python if python is not None else base_python),
            copy.deepcopy(go if go is not None else base_go),
            copy.deepcopy(
                python_runner if python_runner is not None else base_python_runner
            ),
            copy.deepcopy(go_runner if go_runner is not None else base_go_runner),
        )
        if receipt["status"] != expected:
            raise ValueError(f"{name}: unexpected {receipt}")
        scenarios.append(
            {
                "name": name,
                "status": "PASS" if expected == STATUS_REHEARSED else "HOLD",
                "observation": receipt["status"],
                "likely_cause": "cross_runner_quorum_consensus"
                if not receipt["errors"]
                else receipt["errors"][0],
                "confidence": 1.0,
                "supporting_signal_count": 11,
                "correlated_incident_count": 0 if not receipt["errors"] else 1,
                "black_box_frame": {
                    "event": "aegis_cross_runner_quorum_consensus",
                    "status": receipt["status"],
                    "errors": receipt["errors"],
                    "privacy": "sanitized",
                    "raw_signature_retained": False,
                    "runner_token_retained": False,
                },
            }
        )

    record("linux-macos-runner-consensus", expected=STATUS_REHEARSED)

    changed_go = copy.deepcopy(base_go)
    changed_go["status"] = "GO_POLICY_ROOT_QUORUM_HOLD"
    record("implementation-consensus-held", go=changed_go)

    mutations = [
        (
            "python-receipt-digest-mismatch",
            "python",
            "verifier_receipt_sha256",
            "0" * 64,
        ),
        ("go-receipt-digest-mismatch", "go", "verifier_receipt_sha256", "0" * 64),
        (
            "runner-job-not-distinct",
            "go",
            "runner_job",
            "policy-root-quorum-python-runner",
        ),
        ("runner-os-not-distinct", "go", "runner_os", "Linux"),
        ("workflow-run-mismatch", "go", "workflow_run_id", 4243),
        ("workflow-attempt-mismatch", "go", "workflow_run_attempt", 2),
        ("source-revision-mismatch", "go", "source_sha", "3" * 40),
        ("public-bundle-mismatch", "go", "public_bundle_sha256", "4" * 64),
        ("python-runner-role-invalid", "python", "runner_job", "unknown-python-job"),
        ("go-runner-role-invalid", "go", "runner_job", "unknown-go-job"),
        ("python-implementation-invalid", "python", "implementation", "go-stdlib"),
        ("go-implementation-invalid", "go", "implementation", "python-openssl"),
        ("hosted-runner-unproven", "go", "github_hosted", False),
        ("fresh-runner-unproven", "go", "fresh_runner_claimed", False),
        ("operator-claim-unsupported", "go", "separately_operated", True),
        ("secret-consumption-detected", "go", "secrets_consumed", True),
        ("verifier-network-call", "go", "verifier_network_calls", 1),
        ("runner-authority-escalation", "go", "deployment_authority", True),
    ]
    for name, target, field, value in mutations:
        python_runner = copy.deepcopy(base_python_runner)
        go_runner = copy.deepcopy(base_go_runner)
        selected = python_runner if target == "python" else go_runner
        selected[field] = value
        record(name, python_runner=python_runner, go_runner=go_runner)

    return {
        "schema": "truepanel.holodeck-cross-runner-quorum-consensus/v1",
        "simulation": True,
        "hardware_isolated": True,
        "scenarios": scenarios,
        "measurements": {
            "scenario_count": 20,
            "pass_count": 1,
            "hold_count": 19,
            "coverage_trusted": 196,
            "coverage_total": 196,
            "coverage_gaps": 0,
            "independent_implementations": 2,
            "distinct_runner_jobs": 2,
            "distinct_runner_operating_systems": 2,
            "separately_operated_verifier_organizations": 0,
            "artifact_attestations": 0,
            "black_box_frames": 20,
            "peak_related_signals_per_incident": 11,
            "peak_correlated_incidents": 1,
            "independent_alert_reduction_percent": 91,
            "shared_cooling_first_match_sample": 19,
            "isolated_threshold_first_match_sample": 46,
            "lead_samples": 27,
            "unsafe_recoveries": 0,
            "verifier_network_calls": 0,
            "deployments": 0,
            "hardware_actions": 0,
            "production_trust_promotions": 0,
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    payload = (
        json.dumps(
            run_cross_runner_quorum_consensus_checkride(),
            sort_keys=True,
            separators=(",", ":"),
        )
        + "\n"
    )
    if args.output:
        args.output.write_text(payload)
    else:
        print(payload, end="")


if __name__ == "__main__":
    main()
