import json
from pathlib import Path

import pytest

from truepanel.aegis.coverage import coverage_matrix
from truepanel.aegis.rehearsal import rehearse_recovery_paths
from truepanel.holodeck.aegis_measured_recovery import (
    measured_recovery_report,
    replay_synthetic_cooling,
)

ROOT = Path(__file__).resolve().parents[1]


def test_measured_recovery_runs_detector_and_persists_black_box():
    report = measured_recovery_report()
    assert report == json.loads(
        (ROOT / "docs/evidence/aegis-measured-recovery-v1.json").read_text()
    )
    result = report["scenarios"]["recovered"]
    assert (
        result["first_correlated_sample"],
        result["first_threshold_sample"],
        result["lead_samples"],
    ) == (19, 46, 27)
    assert result["incident"]["incident_id"] == "aegis:shared-cooling"
    assert result["incident"]["confidence"] == 0.83
    assert len(result["independent_threshold_codes"]) == 2
    assert len(result["black_box_frames"]) == 3
    assert result["verification"] == "LAB_VERIFIED"
    assert result["terminal_recovery_streak"] == 3


def test_counterexamples_and_authority():
    results = measured_recovery_report()["scenarios"]
    for case in ("ambient_only", "workload_only"):
        assert results[case]["incident"] is None
        assert results[case]["verification"] == "NO_SHARED_CAUSE"
    for case in ("thermal_lag", "transient_recovery", "unrelated_storage_regression"):
        assert results[case]["verification"] == "HOLD"
    assert not results["unrelated_storage_regression"]["terminal_criteria"][
        "unrelated_signals_stable"
    ]
    assert all(
        not (outcome["field_eligible"] or outcome["control_authority"])
        for outcome in results.values()
    )


def test_invalid_and_modified_samples_cannot_borrow_fixture_verdict():
    report = measured_recovery_report()
    rows = report["recordings"]["recovered"]
    with pytest.raises(ValueError, match="complete finite"):
        replay_synthetic_cooling([*rows[:-1], {**rows[-1], "fan.rpm": float("nan")}])
    with pytest.raises(ValueError, match="complete finite"):
        replay_synthetic_cooling([*rows[:-1], {**rows[-1], "verification": "passed"}])
    result = replay_synthetic_cooling([*rows[:-1], {**rows[-1], "fan.rpm": 900}])
    assert (
        result["recording_sha256"]
        != report["scenarios"]["recovered"]["recording_sha256"]
    )
    assert result["verification"] == "HOLD"


def test_catalog_matrix_and_named_replay_bindings():
    matrix = coverage_matrix(rehearse_recovery_paths())
    assert not matrix["contract_errors"] and not matrix["gaps"]
    report = measured_recovery_report()
    for code, (positive, negative) in report["coverage_links"].items():
        row = next(row for row in matrix["entries"] if row["code"] == code)
        assert (
            row["detector"]
            and row["diagnostic_evidence"]
            and row["actionable_guidance"]
        )
        assert row["verification"]["machine_verifiable"]
        assert row["verification"]["criteria"]
        assert report["scenarios"][positive]["verification"] == "LAB_VERIFIED"
        assert report["scenarios"][negative]["verification"] == "HOLD"
