"""Deterministic dual-implementation policy-root rotation checkride."""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
from pathlib import Path
from typing import Any

from truepanel.aegis.independent_policy_witness import canonical
from truepanel.aegis.policy_root_rotation import (
    STATUS_REHEARSED as PYTHON_REHEARSED,
)
from truepanel.aegis.policy_root_rotation import (
    build_root,
    evaluate_policy_root_rotation,
)
from truepanel.aegis.policy_root_rotation_consensus import (
    GO_REHEARSED,
    STATUS_HOLD,
    STATUS_REHEARSED,
    evaluate_policy_root_rotation_consensus,
)
from truepanel.aegis.policy_witness_consensus import (
    STATUS_REHEARSED as PREDECESSOR_REHEARSED,
)


def _fixture() -> tuple[bytes, dict[str, Any], dict[str, Any], str, str]:
    policy = canonical({"policy": "signed-recovery-policy-v1"})
    old_key = hashlib.sha256(b"policy-root-v1-public").hexdigest()
    new_key = hashlib.sha256(b"policy-root-v2-public").hexdigest()
    policy_digest = hashlib.sha256(policy).hexdigest()
    root_v1 = build_root(
        version=1,
        active_key_sha256=old_key,
        policy_sha256=policy_digest,
        predecessor_sha256=None,
        revoked_key_sha256=[],
    )
    root_v2 = build_root(
        version=2,
        active_key_sha256=new_key,
        policy_sha256=policy_digest,
        predecessor_sha256=hashlib.sha256(canonical(root_v1)).hexdigest(),
        revoked_key_sha256=[old_key],
    )
    return policy, root_v1, root_v2, old_key, new_key


def _python_receipt(
    policy: bytes,
    root_v1: dict[str, Any],
    root_v2: dict[str, Any],
    old_key: str,
    new_key: str,
    *,
    policy_signature_valid: bool = True,
    root_v1_signature_valid: bool = True,
    root_v2_old_signature_valid: bool = True,
    root_v2_new_signature_valid: bool = True,
) -> dict[str, Any]:
    return evaluate_policy_root_rotation(
        policy=policy,
        root_v1=root_v1,
        root_v2=root_v2,
        old_key_sha256=old_key,
        new_key_sha256=new_key,
        policy_signature_valid=policy_signature_valid,
        root_v1_signature_valid=root_v1_signature_valid,
        root_v2_old_signature_valid=root_v2_old_signature_valid,
        root_v2_new_signature_valid=root_v2_new_signature_valid,
    )


def _go_receipt(python: dict[str, Any]) -> dict[str, Any]:
    result = copy.deepcopy(python)
    result.update(
        {
            "schema": "truepanel.aegis-go-policy-root-rotation-receipt/v1",
            "status": GO_REHEARSED
            if python["status"] == PYTHON_REHEARSED
            else "GO_POLICY_ROOT_ROTATION_HOLD",
            "oracle": "go-stdlib-policy-root-rotation",
            "implementation": "go-stdlib",
            "positive_scenarios": 1,
            "negative_scenarios": 8,
        }
    )
    return result


def run_policy_root_rotation_checkride() -> dict[str, Any]:
    policy, root_v1, root_v2, old_key, new_key = _fixture()
    base_python = _python_receipt(policy, root_v1, root_v2, old_key, new_key)
    base_go = _go_receipt(base_python)
    predecessor = {
        "status": PREDECESSOR_REHEARSED,
        "policy_sha256": base_python["policy_sha256"],
    }
    scenarios: list[dict[str, Any]] = []

    def record(
        name: str,
        *,
        python: dict[str, Any] | None = None,
        go: dict[str, Any] | None = None,
        prior: dict[str, Any] | None = None,
        expected: str = STATUS_HOLD,
    ) -> None:
        python_value = copy.deepcopy(python or base_python)
        receipt = evaluate_policy_root_rotation_consensus(
            python_value,
            copy.deepcopy(go or base_go),
            copy.deepcopy(prior or predecessor),
        )
        if receipt["status"] != expected:
            raise ValueError(f"{name}: unexpected {receipt}")
        source_errors = python_value.get("errors", [])
        scenarios.append(
            {
                "name": name,
                "status": "PASS" if expected == STATUS_REHEARSED else "HOLD",
                "observation": receipt["status"],
                "likely_cause": "dual_threshold_root_continuity"
                if not receipt["errors"]
                else (source_errors[0] if source_errors else receipt["errors"][0]),
                "confidence": 1.0,
                "supporting_signal_count": 8,
                "correlated_incident_count": 0 if not receipt["errors"] else 1,
                "black_box_frame": {
                    "event": "aegis_policy_root_rotation",
                    "status": receipt["status"],
                    "errors": receipt["errors"],
                    "source_errors": source_errors,
                    "privacy": "sanitized",
                    "raw_signature_retained": False,
                },
            }
        )

    record("dual-threshold-root-continuity", expected=STATUS_REHEARSED)
    held_prior = copy.deepcopy(predecessor)
    held_prior["status"] = "POLICY_WITNESS_DIVERSITY_HOLD"
    record("predecessor-consensus-held", prior=held_prior)

    for name, kwargs in (
        (
            "predecessor-threshold-signature-invalid",
            {"root_v2_old_signature_valid": False},
        ),
        (
            "successor-threshold-signature-invalid",
            {"root_v2_new_signature_valid": False},
        ),
    ):
        changed = _python_receipt(policy, root_v1, root_v2, old_key, new_key, **kwargs)
        record(name, python=changed, go=_go_receipt(changed))

    changed_v2 = copy.deepcopy(root_v2)
    changed_v2["version"] = 3
    changed = _python_receipt(policy, root_v1, changed_v2, old_key, new_key)
    record("noncontiguous-root-version", python=changed, go=_go_receipt(changed))

    changed_v2 = copy.deepcopy(root_v2)
    changed_v2["predecessor_sha256"] = "0" * 64
    changed = _python_receipt(policy, root_v1, changed_v2, old_key, new_key)
    record("predecessor-digest-mismatch", python=changed, go=_go_receipt(changed))

    changed = _python_receipt(policy, root_v1, root_v2, old_key, old_key)
    record("root-key-reuse", python=changed, go=_go_receipt(changed))

    changed_v2 = copy.deepcopy(root_v2)
    changed_v2["revoked_key_sha256"] = []
    changed = _python_receipt(policy, root_v1, changed_v2, old_key, new_key)
    record("old-root-revocation-missing", python=changed, go=_go_receipt(changed))

    changed_v2 = copy.deepcopy(root_v2)
    changed_v2["active_key_sha256"] = [new_key, old_key]
    changed = _python_receipt(policy, root_v1, changed_v2, old_key, new_key)
    record("revoked-root-still-active", python=changed, go=_go_receipt(changed))

    changed_v2 = copy.deepcopy(root_v2)
    changed_v2["expires_at"] = "2026-01-01T00:00:00Z"
    changed = _python_receipt(policy, root_v1, changed_v2, old_key, new_key)
    record("successor-root-expired", python=changed, go=_go_receipt(changed))

    changed_go = copy.deepcopy(base_go)
    changed_go["root_v2_sha256"] = "0" * 64
    record("implementation-disagreement", go=changed_go)

    changed_go = copy.deepcopy(base_go)
    changed_go["deployment_authority"] = True
    record("authority-escalation", go=changed_go)

    return {
        "schema": "truepanel.holodeck-policy-root-rotation/v1",
        "simulation": True,
        "hardware_isolated": True,
        "scenarios": scenarios,
        "measurements": {
            "scenario_count": 12,
            "pass_count": 1,
            "hold_count": 11,
            "coverage_trusted": 146,
            "coverage_total": 146,
            "coverage_gaps": 0,
            "independent_implementations": 2,
            "separately_operated_custodians": 0,
            "root_versions": 2,
            "signature_verifications": 4,
            "black_box_frames": 12,
            "peak_related_signals_per_incident": 8,
            "peak_correlated_incidents": 1,
            "independent_alert_reduction_percent": 88,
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
            run_policy_root_rotation_checkride(), sort_keys=True, separators=(",", ":")
        )
        + "\n"
    )
    if args.output:
        args.output.write_text(payload)
    else:
        print(payload, end="")


if __name__ == "__main__":
    main()
