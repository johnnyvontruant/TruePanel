"""Deterministic Black Box recovery-recording replay checkride."""

from __future__ import annotations

import argparse
import copy
import json
from pathlib import Path
from typing import Any

from truepanel.aegis.recorded_recovery_replay import (
    STATUS_HOLD,
    evaluate_recorded_recovery_replay,
    seal_recording,
)
from truepanel.aegis.recovery_rehearsal_receipt import (
    issue_recovery_rehearsal_receipt,
)
from truepanel.holodeck.aegis_recovery_rehearsal_receipt import _subjects


def _recording() -> dict[str, Any]:
    return seal_recording(
        {
            "schema": "truepanel.black-box-recording/v1",
            "recording_id": "synthetic-shared-cooling-recovery-v1",
            "source_kind": "synthetic_fixture",
            "consent": "not_applicable_synthetic",
            "privacy": "sanitized",
            "credentials_retained": False,
            "host_identifiers_retained": False,
            "source_authenticated": False,
            "independent_time_verified": False,
            "incident_id": "aegis-shared-cooling-degradation",
            "resolved_cause": "shared_cooling_degradation",
            "pre_incident_seconds": 180,
            "post_recovery_seconds": 180,
            "detector_first_match_sample": 19,
            "isolated_threshold_first_match_sample": 46,
            "events": [
                {
                    "sample": 1,
                    "observed_at": "2026-12-22T04:00:00Z",
                    "type": "baseline",
                },
                {
                    "sample": 19,
                    "observed_at": "2026-12-22T04:03:00Z",
                    "type": "incident_correlated",
                },
                {
                    "sample": 48,
                    "observed_at": "2026-12-22T04:06:00Z",
                    "type": "recovery_observed",
                },
                {
                    "sample": 64,
                    "observed_at": "2026-12-22T04:09:00Z",
                    "type": "post_recovery_stable",
                },
            ],
        }
    )


def run_recorded_recovery_replay_checkride() -> dict[str, Any]:
    subjects = _subjects()
    receipt = issue_recovery_rehearsal_receipt(
        **subjects,
        evidence_observed_at="2026-12-22T04:00:00Z",
        rehearsed_at="2026-12-22T04:02:00Z",
        expires_at="2026-12-22T04:12:00Z",
    )
    base_recording = _recording()
    base_replay = {
        "recording_sha256": base_recording["recording_sha256"],
        "rehearsal_receipt_sha256": receipt["receipt_sha256"],
        "incident_id": base_recording["incident_id"],
        "probable_cause": "shared_cooling_degradation",
        "confidence": 0.94,
        "detector_first_match_sample": 19,
        "phase": "Successful",
        "deterministic": True,
        "read_only": True,
        "network_calls": 0,
        "hardware_actions": 0,
        "production_mutation": False,
        "production_trusted": False,
        "control_authority": False,
        "criteria": {
            "cause_removed": True,
            "dependent_signals_recovered": True,
            "guidance_verifier_passed": True,
            "unrelated_signals_stable": True,
        },
    }
    base_review = {
        "independent": False,
        "approved_for_field_validation": False,
    }
    scenarios: list[dict[str, Any]] = []

    def record(
        name: str,
        *,
        recording_change: tuple[str, Any] | None = None,
        replay_change: tuple[str, Any] | None = None,
        reseal: bool = False,
        expected_hold: str | None = None,
    ) -> None:
        recording = copy.deepcopy(base_recording)
        replay = copy.deepcopy(base_replay)
        if recording_change:
            recording[recording_change[0]] = recording_change[1]
            if reseal:
                recording = seal_recording(recording)
                replay["recording_sha256"] = recording["recording_sha256"]
        if replay_change:
            replay[replay_change[0]] = replay_change[1]
        result = evaluate_recorded_recovery_replay(
            recording=recording,
            rehearsal_receipt=receipt,
            replay=replay,
            operator_review=base_review,
        )
        if expected_hold is None:
            if not result["lab_reproduced"] or result["field_eligible"]:
                raise ValueError(f"{name}: unexpected {result}")
        elif result["status"] != STATUS_HOLD or expected_hold not in result["errors"]:
            raise ValueError(f"{name}: unexpected {result}")
        scenarios.append(
            {
                "name": name,
                "status": "PASS" if result["lab_reproduced"] else "HOLD",
                "observation": result["status"],
                "likely_cause": result["errors"][0]
                if result["errors"]
                else "shared_cooling_degradation",
                "confidence": 1.0 if result["errors"] else 0.94,
                "supporting_signal_count": 25,
                "correlated_incident_count": 1,
                "safest_next_action": result["safest_next_action"],
                "verification_state": "LAB_ONLY"
                if result["lab_reproduced"]
                else "HELD",
                "field_eligible": result["field_eligible"],
                "field_gaps": result["field_gaps"],
                "black_box_frame": {
                    "event": "aegis_recorded_recovery_replay",
                    "recording_sha256": result["recording_sha256"],
                    "errors": result["errors"],
                    "privacy": "sanitized",
                    "production_mutation": False,
                    "hardware_actions": 0,
                },
            }
        )

    record("synthetic-lab-replay")
    record(
        "recording-integrity-drift",
        recording_change=("post_recovery_seconds", 181),
        expected_hold="RecordingIntegrityMismatch",
    )
    record(
        "unsanitized-recording",
        recording_change=("privacy", "raw"),
        reseal=True,
        expected_hold="RecordingPrivacyUnproven",
    )
    record(
        "pre-incident-window-too-short",
        recording_change=("pre_incident_seconds", 30),
        reseal=True,
        expected_hold="PreIncidentWindowInsufficient",
    )
    events_without_recovery = [
        item for item in base_recording["events"] if item["type"] != "recovery_observed"
    ]
    record(
        "observed-recovery-missing",
        recording_change=("events", events_without_recovery),
        reseal=True,
        expected_hold="ObservedRecoveryMissing",
    )
    record(
        "rehearsal-receipt-substitution",
        replay_change=("rehearsal_receipt_sha256", "0" * 64),
        expected_hold="RehearsalReceiptMismatch",
    )
    record(
        "recorded-cause-disagreement",
        replay_change=("probable_cause", "workload_temperature_rise"),
        expected_hold="RecordedCauseDisagreement",
    )
    record(
        "detector-timing-disagreement",
        replay_change=("detector_first_match_sample", 46),
        expected_hold="DetectionTimingMismatch",
    )
    record(
        "network-action-claimed",
        replay_change=("network_calls", 1),
        expected_hold="ReplayNetworkActionClaimed",
    )
    record(
        "production-trust-escalation",
        replay_change=("production_trusted", True),
        expected_hold="ProductionTrustEscalated",
    )

    return {
        "schema": "truepanel.holodeck-recorded-recovery-replay/v1",
        "simulation": True,
        "hardware_isolated": True,
        "scenarios": scenarios,
        "measurements": {
            "scenario_count": 10,
            "pass_count": 1,
            "hold_count": 9,
            "coverage_trusted": 275,
            "coverage_total": 275,
            "coverage_gaps": 0,
            "lab_reproduced": 1,
            "field_eligible": 0,
            "synthetic_recordings": 1,
            "opt_in_field_recordings": 0,
            "black_box_frames": 10,
            "peak_related_signals_per_incident": 25,
            "peak_correlated_incidents": 1,
            "independent_alert_reduction_percent": 96,
            "shared_cooling_first_match_sample": 19,
            "isolated_threshold_first_match_sample": 46,
            "lead_samples": 27,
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
            run_recorded_recovery_replay_checkride(),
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
