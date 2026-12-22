from __future__ import annotations

import copy
import json
from pathlib import Path

from truepanel.aegis.recovery_rehearsal_receipt import (
    STATUS_HOLD,
    STATUS_TRUSTED,
    canonical_sha256,
    evaluate_recovery_rehearsal_receipt,
    issue_recovery_rehearsal_receipt,
)
from truepanel.holodeck.aegis_recovery_rehearsal_receipt import (
    _subjects,
    run_recovery_rehearsal_receipt_checkride,
)

ROOT = Path(__file__).resolve().parents[1]
CHECKRIDE = ROOT / "docs/evidence/aegis-recovery-rehearsal-receipt-v1.json"


def _receipt():
    subjects = _subjects()
    receipt = issue_recovery_rehearsal_receipt(
        **subjects,
        evidence_observed_at="2026-12-21T04:00:00Z",
        rehearsed_at="2026-12-21T04:02:00Z",
        expires_at="2026-12-21T04:12:00Z",
    )
    return subjects, receipt


def test_fresh_exact_rehearsal_is_trusted_and_authority_free():
    subjects, receipt = _receipt()
    result = evaluate_recovery_rehearsal_receipt(
        receipt, **subjects, now_utc="2026-12-21T04:03:00Z"
    )
    assert result["status"] == STATUS_TRUSTED
    assert result["errors"] == []
    assert result["production_trusted"] is False
    assert result["control_authority"] is False


def test_receipt_integrity_and_every_subject_are_bound():
    subjects, receipt = _receipt()
    assert receipt["receipt_sha256"] == canonical_sha256(
        {key: value for key, value in receipt.items() if key != "receipt_sha256"}
    )
    for name in ("incident", "guidance", "verification", "simulation", "black_box"):
        changed = copy.deepcopy(subjects)
        changed[name]["unexpected"] = True
        result = evaluate_recovery_rehearsal_receipt(
            receipt, **changed, now_utc="2026-12-21T04:03:00Z"
        )
        assert result["status"] == STATUS_HOLD
        assert any(error.endswith("SubjectMismatch") for error in result["errors"])


def test_expired_inconclusive_and_unsafe_receipts_hold():
    subjects, receipt = _receipt()
    expired = evaluate_recovery_rehearsal_receipt(
        receipt, **subjects, now_utc="2026-12-21T04:12:01Z"
    )
    assert expired["status"] == STATUS_HOLD
    assert "ReceiptExpired" in expired["errors"]

    for field, value, error in (
        ("phase", "Inconclusive", "RehearsalNotSuccessful"),
        ("production_mutation", True, "ProductionMutationClaimed"),
        ("hardware_actions", 1, "HardwareActionClaimed"),
        ("network_calls", 1, "NetworkActionClaimed"),
    ):
        changed = copy.deepcopy(receipt)
        changed[field] = value
        result = evaluate_recovery_rehearsal_receipt(
            changed, **subjects, now_utc="2026-12-21T04:03:00Z"
        )
        assert result["status"] == STATUS_HOLD
        assert error in result["errors"]


def test_checkride_is_deterministic_correlated_and_preserves_cooling_proof():
    result = run_recovery_rehearsal_receipt_checkride()
    assert result == json.loads(CHECKRIDE.read_bytes())
    measurements = result["measurements"]
    assert measurements["coverage_total"] == measurements["coverage_trusted"] == 265
    assert measurements["scenario_count"] == 11
    assert measurements["pass_count"] == 1
    assert measurements["hold_count"] == 10
    assert measurements["bound_subjects"] == 5
    assert measurements["independent_alert_reduction_percent"] == 96
    assert measurements["lead_samples"] == 27
    assert measurements["unsafe_recoveries"] == 0


def test_ci_mobile_hangar_and_prior_art_contracts():
    builder = (ROOT / ".github/workflows/aegis-attested-quorum-builder.yml").read_text()
    ui = (ROOT / "truepanel/web/static/reliability-view.js").read_text()
    report = (ROOT / "docs/AEGIS_RECOVERY_REHEARSAL_RECEIPTS.md").read_text()
    registry = (ROOT / "truepanel/hangar/registry.json").read_text()
    for term in (
        "aegis_recovery_rehearsal_receipt",
        "aegis-recovery-rehearsal-receipt-v1.json",
    ):
        assert term in builder
    assert "Recovery Rehearsal Receipt" in ui and "265 / 265 COVERED" in ui
    assert "ag-recovery-rehearsal-receipt" in ui
    assert "@media(max-width:760px)" in ui
    assert "TP-EXP-0095" in registry
    for term in (
        "Argo Rollouts",
        "LitmusChaos",
        "PyRCA",
        "Stronghold",
        "AGPL-3.0-only",
        "rejected",
    ):
        assert term in report
