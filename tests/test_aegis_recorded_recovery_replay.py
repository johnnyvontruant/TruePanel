from __future__ import annotations

import copy
import json
from pathlib import Path

from truepanel.aegis.recorded_recovery_replay import (
    STATUS_HOLD,
    STATUS_LAB_REPRODUCED,
    evaluate_recorded_recovery_replay,
    recording_digest,
)
from truepanel.aegis.recovery_rehearsal_receipt import (
    issue_recovery_rehearsal_receipt,
)
from truepanel.holodeck.aegis_recorded_recovery_replay import (
    _recording,
    run_recorded_recovery_replay_checkride,
)
from truepanel.holodeck.aegis_recovery_rehearsal_receipt import _subjects

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = ROOT / "docs/evidence/aegis-recorded-recovery-replay-v1.json"


def _inputs():
    recording = _recording()
    receipt = issue_recovery_rehearsal_receipt(
        **_subjects(),
        evidence_observed_at="2026-12-22T04:00:00Z",
        rehearsed_at="2026-12-22T04:02:00Z",
        expires_at="2026-12-22T04:12:00Z",
    )
    replay = {
        "recording_sha256": recording["recording_sha256"],
        "rehearsal_receipt_sha256": receipt["receipt_sha256"],
        "incident_id": recording["incident_id"],
        "probable_cause": recording["resolved_cause"],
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
    review = {"independent": False, "approved_for_field_validation": False}
    return recording, receipt, replay, review


def test_synthetic_replay_reproduces_in_lab_but_cannot_claim_field_validity():
    recording, receipt, replay, review = _inputs()
    result = evaluate_recorded_recovery_replay(
        recording=recording,
        rehearsal_receipt=receipt,
        replay=replay,
        operator_review=review,
    )
    assert result["status"] == STATUS_LAB_REPRODUCED
    assert result["lab_reproduced"] is True
    assert result["field_eligible"] is False
    assert "SyntheticSourceNotFieldEvidence" in result["field_gaps"]
    assert "IndependentOperatorReviewMissing" in result["field_gaps"]
    assert "RecordingSourceAuthenticationMissing" in result["field_gaps"]
    assert "IndependentRecordingTimeMissing" in result["field_gaps"]
    assert result["control_authority"] is False


def test_field_candidate_requires_explicit_source_time_consent_and_review():
    recording, receipt, replay, _review = _inputs()
    recording.update(
        source_kind="opt_in_field_recording",
        consent="explicit_opt_in",
        source_authenticated=True,
        independent_time_verified=True,
    )
    recording["recording_sha256"] = recording_digest(recording)
    replay["recording_sha256"] = recording["recording_sha256"]
    review = {"independent": True, "approved_for_field_validation": True}
    result = evaluate_recorded_recovery_replay(
        recording=recording,
        rehearsal_receipt=receipt,
        replay=replay,
        operator_review=review,
    )
    assert result["status"] == STATUS_LAB_REPRODUCED
    assert result["field_eligible"] is True
    assert result["field_gaps"] == []
    assert result["control_authority"] is False
    assert result["production_trusted"] is False


def test_recording_integrity_privacy_and_order_fail_closed():
    recording, receipt, replay, review = _inputs()
    cases = []
    drifted = copy.deepcopy(recording)
    drifted["post_recovery_seconds"] = 181
    cases.append((drifted, "RecordingIntegrityMismatch"))
    unsanitized = copy.deepcopy(recording)
    unsanitized["privacy"] = "raw"
    unsanitized["recording_sha256"] = recording_digest(unsanitized)
    cases.append((unsanitized, "RecordingPrivacyUnproven"))
    reordered = copy.deepcopy(recording)
    reordered["events"] = list(reversed(reordered["events"]))
    reordered["recording_sha256"] = recording_digest(reordered)
    cases.append((reordered, "RecordingOrderInvalid"))

    for candidate, error in cases:
        changed_replay = copy.deepcopy(replay)
        changed_replay["recording_sha256"] = candidate["recording_sha256"]
        result = evaluate_recorded_recovery_replay(
            recording=candidate,
            rehearsal_receipt=receipt,
            replay=changed_replay,
            operator_review=review,
        )
        assert result["status"] == STATUS_HOLD
        assert error in result["errors"]


def test_replay_mismatch_and_authority_claims_hold():
    recording, receipt, replay, review = _inputs()
    for field, value, error in (
        ("rehearsal_receipt_sha256", "0" * 64, "RehearsalReceiptMismatch"),
        ("probable_cause", "workload_temperature_rise", "RecordedCauseDisagreement"),
        ("network_calls", 1, "ReplayNetworkActionClaimed"),
        ("hardware_actions", 1, "ReplayHardwareActionClaimed"),
        ("production_trusted", True, "ProductionTrustEscalated"),
    ):
        changed = copy.deepcopy(replay)
        changed[field] = value
        result = evaluate_recorded_recovery_replay(
            recording=recording,
            rehearsal_receipt=receipt,
            replay=changed,
            operator_review=review,
        )
        assert result["status"] == STATUS_HOLD
        assert error in result["errors"]


def test_checkride_is_deterministic_correlated_and_retains_detection_lead():
    result = run_recorded_recovery_replay_checkride()
    assert result == json.loads(EVIDENCE.read_bytes())
    measurements = result["measurements"]
    assert measurements["coverage_total"] == measurements["coverage_trusted"] == 275
    assert measurements["scenario_count"] == 10
    assert measurements["pass_count"] == 1
    assert measurements["hold_count"] == 9
    assert measurements["field_eligible"] == 0
    assert measurements["independent_alert_reduction_percent"] == 96
    assert measurements["lead_samples"] == 27
    assert measurements["hardware_actions"] == 0
    assert all(not item["field_eligible"] for item in result["scenarios"])


def test_ci_mobile_hangar_and_prior_art_contracts():
    workflow = (
        ROOT / ".github/workflows/aegis-attested-quorum-builder.yml"
    ).read_text()
    ui = (ROOT / "truepanel/web/static/reliability-view.js").read_text()
    report = (ROOT / "docs/AEGIS_RECORDED_RECOVERY_REPLAY.md").read_text()
    registry = (ROOT / "truepanel/hangar/registry.json").read_text()
    assert "aegis_recorded_recovery_replay" in workflow
    assert "aegis-recorded-recovery-replay-v1.json" in workflow
    assert "Recorded Recovery Replay" in ui and "275 / 275 COVERED" in ui
    assert "ag-recorded-recovery-replay" in ui
    assert "@media(max-width:760px)" in ui
    assert "TP-EXP-0096" in registry
    for term in (
        "Rewind",
        "OpenFleet Replay",
        "Faultline",
        "SpanReplay",
        "Apache-2.0",
        "MIT",
        "rejected",
    ):
        assert term in report
