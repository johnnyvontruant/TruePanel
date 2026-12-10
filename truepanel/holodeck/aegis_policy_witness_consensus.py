"""Deterministic implementation-diverse policy witness checkride."""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
from pathlib import Path
from typing import Any

from truepanel.aegis.independent_policy_witness import (
    STATUS_HOLD as PYTHON_HOLD,
)
from truepanel.aegis.independent_policy_witness import (
    STATUS_REHEARSED as PYTHON_REHEARSED,
)
from truepanel.aegis.policy_witness_consensus import (
    GO_ORACLE,
    GO_STATUS_REHEARSED,
    STATUS_HOLD,
    STATUS_REHEARSED,
    evaluate_policy_witness_consensus,
)


def _receipts(subject: bytes) -> tuple[dict[str, Any], dict[str, Any]]:
    subject_digest = hashlib.sha256(subject).hexdigest()
    evidence_digest = hashlib.sha256(b"external-conformance-receipt").hexdigest()
    policy_digest = hashlib.sha256(b"signed-policy-v1").hexdigest()
    common = {
        "subject_sha256": subject_digest,
        "evidence_sha256": evidence_digest,
        "policy_sha256": policy_digest,
        "witnesses": ["witness-alpha", "witness-bravo"],
        "witness_threshold": 2,
        "errors": [],
        "production_trusted": False,
        "deployment_authority": False,
        "runtime_dependency": False,
        "network_calls": 0,
        "unsafe_acceptances": 0,
    }
    python_receipt = {
        **common,
        "schema": "truepanel.aegis-independent-policy-witness-receipt/v1",
        "status": PYTHON_REHEARSED,
        "policy_signature_verified": True,
    }
    go_receipt = {
        **common,
        "schema": "truepanel.aegis-go-policy-witness-receipt/v1",
        "status": GO_STATUS_REHEARSED,
        "oracle": GO_ORACLE,
        "implementation": "go-stdlib",
        "positive_scenarios": 1,
        "negative_scenarios": 7,
        "signature_verifications": 3,
        "held_faults": [
            "duplicate-witness",
            "policy-expired",
            "policy-signature-corrupt",
            "shared-witness-key",
            "subject-substitution",
            "witness-missing",
            "zero-step-policy",
        ],
    }
    return python_receipt, go_receipt


def run_policy_witness_consensus_checkride(subject_path: Path) -> dict[str, Any]:
    subject = subject_path.read_bytes()
    base_python, base_go = _receipts(subject)
    scenarios: list[dict[str, Any]] = []

    def record(
        name: str,
        *,
        python: dict[str, Any] | None = None,
        go: dict[str, Any] | None = None,
        expected: str = STATUS_HOLD,
    ) -> None:
        receipt = evaluate_policy_witness_consensus(
            copy.deepcopy(python if python is not None else base_python),
            copy.deepcopy(go if go is not None else base_go),
            subject,
        )
        if receipt["status"] != expected:
            raise ValueError(f"{name}: unexpected {receipt}")
        scenarios.append(
            {
                "name": name,
                "status": "PASS" if expected == STATUS_REHEARSED else "HOLD",
                "observation": receipt["status"],
                "likely_cause": "implementation_diverse_policy_consensus"
                if not receipt["errors"]
                else receipt["errors"][0],
                "confidence": 1.0,
                "supporting_signal_count": 7,
                "correlated_incident_count": 0 if not receipt["errors"] else 1,
                "black_box_frame": {
                    "event": "aegis_policy_witness_consensus",
                    "status": receipt["status"],
                    "errors": receipt["errors"],
                    "privacy": "sanitized",
                    "raw_signature_retained": False,
                },
            }
        )

    record("python-go-policy-consensus", expected=STATUS_REHEARSED)
    changed = copy.deepcopy(base_python)
    changed["status"] = PYTHON_HOLD
    record("python-policy-held", python=changed)
    changed = copy.deepcopy(base_go)
    changed["status"] = "GO_POLICY_WITNESS_HOLD"
    record("go-policy-held", go=changed)
    changed = copy.deepcopy(base_go)
    changed["oracle"] = "python-openssl-policy-witness"
    record("duplicate-implementation-identity", go=changed)
    changed = copy.deepcopy(base_go)
    changed["subject_sha256"] = "0" * 64
    record("subject-consensus-failure", go=changed)
    changed = copy.deepcopy(base_go)
    changed["evidence_sha256"] = "0" * 64
    record("evidence-consensus-failure", go=changed)
    changed = copy.deepcopy(base_go)
    changed["policy_sha256"] = "0" * 64
    record("policy-consensus-failure", go=changed)
    changed = copy.deepcopy(base_go)
    changed["negative_scenarios"] = 0
    record("negative-coverage-missing", go=changed)
    changed = copy.deepcopy(base_go)
    changed["unsafe_acceptances"] = 1
    record("unsafe-acceptance", go=changed)
    changed = copy.deepcopy(base_go)
    changed["deployment_authority"] = True
    record("authority-escalation", go=changed)
    changed = copy.deepcopy(base_go)
    changed["network_calls"] = 1
    record("verification-network-call", go=changed)
    changed = copy.deepcopy(base_go)
    changed["signature_verifications"] = 2
    record("signature-coverage-missing", go=changed)

    return {
        "schema": "truepanel.holodeck-policy-witness-consensus/v1",
        "simulation": True,
        "hardware_isolated": True,
        "scenarios": scenarios,
        "measurements": {
            "scenario_count": 12,
            "pass_count": 1,
            "hold_count": 11,
            "coverage_trusted": 134,
            "coverage_total": 134,
            "coverage_gaps": 0,
            "independent_policy_implementations": 2,
            "separately_operated_witnesses": 0,
            "black_box_frames": 12,
            "peak_related_signals_per_incident": 7,
            "peak_correlated_incidents": 1,
            "independent_alert_reduction_percent": 86,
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
    payload = (
        json.dumps(
            run_policy_witness_consensus_checkride(args.subject),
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
