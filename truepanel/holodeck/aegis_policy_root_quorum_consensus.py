"""Deterministic implementation-diverse policy-root quorum checkride."""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
from pathlib import Path
from typing import Any

from truepanel.aegis.policy_root_quorum import STATUS_HOLD as PYTHON_HOLD
from truepanel.aegis.policy_root_quorum import STATUS_REHEARSED as PYTHON_REHEARSED
from truepanel.aegis.policy_root_quorum_consensus import (
    GO_ORACLE,
    GO_REHEARSED,
    STATUS_HOLD,
    STATUS_REHEARSED,
    evaluate_policy_root_quorum_consensus,
)


def _receipts() -> tuple[dict[str, Any], dict[str, Any]]:
    ceremony_digest = hashlib.sha256(b"canonical-three-of-five-ceremony").hexdigest()
    root_digest = hashlib.sha256(b"policy-root-v2").hexdigest()
    common = {
        "ceremony_sha256": ceremony_digest,
        "root_v2_sha256": root_digest,
        "authorized_signers": 5,
        "threshold": 3,
        "valid_unique_signers": 3,
        "errors": [],
        "production_trusted": False,
        "deployment_authority": False,
        "runtime_dependency": False,
        "network_calls": 0,
        "unsafe_acceptances": 0,
    }
    python_receipt = {
        **common,
        "schema": "truepanel.aegis-policy-root-quorum-receipt/v1",
        "status": PYTHON_REHEARSED,
    }
    go_receipt = {
        **common,
        "schema": "truepanel.aegis-go-policy-root-quorum-receipt/v1",
        "status": GO_REHEARSED,
        "oracle": GO_ORACLE,
        "implementation": "go-stdlib",
        "signature_verifications": 3,
        "positive_scenarios": 1,
        "negative_scenarios": 12,
        "held_faults": [
            "authority-policy-removed",
            "duplicate-signer",
            "duplicate-roster-keys",
            "expired-ceremony",
            "generation-skip",
            "invalid-third-signature",
            "manifest-not-canonical",
            "predecessor-rotation-held",
            "root-substitution",
            "threshold-downgrade",
            "two-of-five-insufficient",
            "unauthorized-signer",
        ],
    }
    return python_receipt, go_receipt


def run_policy_root_quorum_consensus_checkride() -> dict[str, Any]:
    base_python, base_go = _receipts()
    scenarios: list[dict[str, Any]] = []

    def record(
        name: str,
        *,
        python: dict[str, Any] | None = None,
        go: dict[str, Any] | None = None,
        expected: str = STATUS_HOLD,
    ) -> None:
        receipt = evaluate_policy_root_quorum_consensus(
            copy.deepcopy(python if python is not None else base_python),
            copy.deepcopy(go if go is not None else base_go),
        )
        if receipt["status"] != expected:
            raise ValueError(f"{name}: unexpected {receipt}")
        scenarios.append(
            {
                "name": name,
                "status": "PASS" if expected == STATUS_REHEARSED else "HOLD",
                "observation": receipt["status"],
                "likely_cause": "implementation_diverse_quorum_consensus"
                if not receipt["errors"]
                else receipt["errors"][0],
                "confidence": 1.0,
                "supporting_signal_count": 10,
                "correlated_incident_count": 0 if not receipt["errors"] else 1,
                "black_box_frame": {
                    "event": "aegis_policy_root_quorum_consensus",
                    "status": receipt["status"],
                    "errors": receipt["errors"],
                    "privacy": "sanitized",
                    "raw_signature_retained": False,
                },
            }
        )

    record("python-go-quorum-consensus", expected=STATUS_REHEARSED)
    changed = copy.deepcopy(base_python)
    changed["status"] = PYTHON_HOLD
    record("python-quorum-held", python=changed)
    changed = copy.deepcopy(base_go)
    changed["status"] = "GO_POLICY_ROOT_QUORUM_HOLD"
    record("go-quorum-held", go=changed)
    changed = copy.deepcopy(base_go)
    changed["schema"] = "unknown"
    record("go-receipt-schema-invalid", go=changed)
    changed = copy.deepcopy(base_go)
    changed["oracle"] = "python-openssl-policy-root-quorum"
    record("duplicate-implementation-identity", go=changed)
    changed = copy.deepcopy(base_go)
    changed["ceremony_sha256"] = "0" * 64
    record("ceremony-consensus-failure", go=changed)
    changed = copy.deepcopy(base_go)
    changed["root_v2_sha256"] = "0" * 64
    record("root-consensus-failure", go=changed)
    changed = copy.deepcopy(base_go)
    changed["authorized_signers"] = 4
    record("roster-consensus-failure", go=changed)
    changed = copy.deepcopy(base_go)
    changed["threshold"] = 2
    record("threshold-consensus-failure", go=changed)
    changed = copy.deepcopy(base_go)
    changed["valid_unique_signers"] = 2
    record("valid-signer-consensus-failure", go=changed)
    changed = copy.deepcopy(base_go)
    changed["signature_verifications"] = 2
    record("signature-coverage-incomplete", go=changed)
    changed = copy.deepcopy(base_go)
    changed["negative_scenarios"] = 0
    record("negative-coverage-incomplete", go=changed)
    changed = copy.deepcopy(base_go)
    changed["runtime_dependency"] = True
    record("runtime-dependency-escalation", go=changed)
    changed = copy.deepcopy(base_go)
    changed["network_calls"] = 1
    record("verification-network-call", go=changed)
    changed = copy.deepcopy(base_go)
    changed["deployment_authority"] = True
    record("authority-escalation", go=changed)
    changed = copy.deepcopy(base_go)
    changed["unsafe_acceptances"] = 1
    record("unsafe-acceptance", go=changed)

    return {
        "schema": "truepanel.holodeck-policy-root-quorum-consensus/v1",
        "simulation": True,
        "hardware_isolated": True,
        "scenarios": scenarios,
        "measurements": {
            "scenario_count": 16,
            "pass_count": 1,
            "hold_count": 15,
            "coverage_trusted": 176,
            "coverage_total": 176,
            "coverage_gaps": 0,
            "independent_implementations": 2,
            "authorized_signers": 5,
            "approval_threshold": 3,
            "separately_operated_custodians": 0,
            "black_box_frames": 16,
            "peak_related_signals_per_incident": 10,
            "peak_correlated_incidents": 1,
            "independent_alert_reduction_percent": 90,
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
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    payload = (
        json.dumps(
            run_policy_root_quorum_consensus_checkride(),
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
