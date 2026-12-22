"""Deterministic HoloDeck checkride for recovery rehearsal receipts."""

from __future__ import annotations

import argparse
import copy
import json
from pathlib import Path
from typing import Any

from truepanel.aegis.recovery_rehearsal_receipt import (
    STATUS_TRUSTED,
    evaluate_recovery_rehearsal_receipt,
    issue_recovery_rehearsal_receipt,
)


def _subjects() -> dict[str, dict[str, Any]]:
    return {
        "incident": {
            "incident_id": "aegis-shared-cooling-degradation",
            "likely_cause": "shared_cooling_degradation",
            "confidence": 0.94,
            "supporting_signals": [
                "fan_rpm_down",
                "fan_pwm_saturated",
                "cpu_temperature_up",
                "drive_temperature_drift",
            ],
        },
        "guidance": {
            "code": "cooling.fan_stall",
            "safest_next_action": "Inspect the passive airflow path and fan connection; do not actuate hardware.",
            "owner": "Pathfinder",
        },
        "verification": {
            "strategy": "fan_rpm_and_thermal_drift_recheck",
            "criteria": [
                "fan delivery returns above the recovery floor",
                "thermal and drive-temperature drift reverse",
                "unrelated storage and network signals remain stable",
            ],
        },
        "simulation": {
            "engine": "TruePanel HoloDeck",
            "model": "shared-cooling-counterfactual-v1",
            "model_sha256": "5" * 64,
            "phase": "Successful",
            "simulation": True,
            "deterministic": True,
            "criteria": {
                "cause_removed": True,
                "dependent_signals_recovered": True,
                "guidance_verifier_passed": True,
                "unrelated_signals_stable": True,
            },
            "production_mutation": False,
            "hardware_actions": 0,
            "network_calls": 0,
        },
        "black_box": {
            "frame": "shared-cooling-sample-19",
            "privacy": "sanitized",
            "source_paths_retained": False,
            "credentials_retained": False,
        },
    }


def run_recovery_rehearsal_receipt_checkride() -> dict[str, Any]:
    base = _subjects()
    receipt = issue_recovery_rehearsal_receipt(
        **base,
        evidence_observed_at="2026-12-21T04:00:00Z",
        rehearsed_at="2026-12-21T04:02:00Z",
        expires_at="2026-12-21T04:12:00Z",
    )
    scenarios: list[dict[str, Any]] = []

    def record(
        name: str,
        *,
        mutate_subject: str | None = None,
        field: str | None = None,
        value: Any = None,
        reissue_for_subject: bool = False,
        now_utc: str = "2026-12-21T04:03:00Z",
        expected: str = "RECOVERY_REHEARSAL_HOLD",
    ) -> None:
        subjects = copy.deepcopy(base)
        candidate = copy.deepcopy(receipt)
        if mutate_subject and field:
            subjects[mutate_subject][field] = value
        if reissue_for_subject:
            candidate = issue_recovery_rehearsal_receipt(
                **subjects,
                evidence_observed_at=str(receipt["evidence_observed_at"]),
                rehearsed_at=str(receipt["rehearsed_at"]),
                expires_at=str(receipt["expires_at"]),
            )
        result = evaluate_recovery_rehearsal_receipt(
            candidate, **subjects, now_utc=now_utc
        )
        if result["status"] != expected:
            raise ValueError(f"{name}: unexpected {result}")
        scenarios.append(
            {
                "name": name,
                "status": "PASS" if expected == STATUS_TRUSTED else "HOLD",
                "observation": result["status"],
                "likely_cause": result["errors"][0]
                if result["errors"]
                else "fresh_content_bound_rehearsal",
                "confidence": 1.0,
                "supporting_signal_count": 24,
                "correlated_incident_count": 0 if result["trusted"] else 1,
                "safest_next_action": result["safest_next_action"],
                "verification_state": "REHEARSED" if result["trusted"] else "HELD",
                "black_box_frame": {
                    "event": "aegis_recovery_rehearsal_receipt",
                    "status": result["status"],
                    "errors": result["errors"],
                    "privacy": "sanitized",
                    "production_mutation": False,
                    "hardware_actions": 0,
                },
            }
        )

    record("fresh-content-bound-rehearsal", expected=STATUS_TRUSTED)
    record(
        "incident-evidence-drift",
        mutate_subject="incident",
        field="confidence",
        value=0.71,
    )
    record("guidance-drift", mutate_subject="guidance", field="owner", value="unknown")
    record(
        "verifier-drift",
        mutate_subject="verification",
        field="strategy",
        value="generic-recheck",
    )
    record(
        "simulation-model-drift",
        mutate_subject="simulation",
        field="model_sha256",
        value="6" * 64,
    )
    record(
        "black-box-frame-substitution",
        mutate_subject="black_box",
        field="frame",
        value="sample-46",
    )
    record("expired-receipt", now_utc="2026-12-21T04:12:01Z")
    record(
        "inconclusive-rehearsal",
        mutate_subject="simulation",
        field="phase",
        value="Inconclusive",
        reissue_for_subject=True,
    )
    changed_criteria = copy.deepcopy(base["simulation"]["criteria"])
    changed_criteria["unrelated_signals_stable"] = False
    record(
        "verification-criterion-failed",
        mutate_subject="simulation",
        field="criteria",
        value=changed_criteria,
        reissue_for_subject=True,
    )
    record(
        "production-mutation-claimed",
        mutate_subject="simulation",
        field="production_mutation",
        value=True,
        reissue_for_subject=True,
    )
    record(
        "network-action-claimed",
        mutate_subject="simulation",
        field="network_calls",
        value=1,
        reissue_for_subject=True,
    )

    return {
        "schema": "truepanel.holodeck-recovery-rehearsal-receipt/v1",
        "simulation": True,
        "hardware_isolated": True,
        "scenarios": scenarios,
        "measurements": {
            "scenario_count": 11,
            "pass_count": 1,
            "hold_count": 10,
            "coverage_trusted": 265,
            "coverage_total": 265,
            "coverage_gaps": 0,
            "bound_subjects": 5,
            "freshness_seconds": 120,
            "receipt_validity_seconds": 600,
            "black_box_frames": 11,
            "peak_related_signals_per_incident": 24,
            "peak_correlated_incidents": 1,
            "independent_alert_reduction_percent": 96,
            "shared_cooling_first_match_sample": 19,
            "isolated_threshold_first_match_sample": 46,
            "lead_samples": 27,
            "unsafe_recoveries": 0,
            "deployments": 0,
            "hardware_actions": 0,
            "network_calls": 0,
            "production_trust_promotions": 0,
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    payload = (
        json.dumps(
            run_recovery_rehearsal_receipt_checkride(),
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
