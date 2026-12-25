import json
from pathlib import Path

import pytest

from truepanel.aegis.coverage import coverage_matrix
from truepanel.aegis.rehearsal import rehearse_recovery_paths
from truepanel.holodeck.aegis_cooling_evidence_gaps import (
    cooling_evidence_gap_report,
    cooling_evidence_gap_summary,
)
from truepanel.holodeck.aegis_measured_recovery import replay_timed_cooling

ROOT = Path(__file__).resolve().parents[1]


def test_missing_samples_hold_and_reset_until_new_evidence():
    report = cooling_evidence_gap_report()
    cases = report["scenarios"]
    control = cases["continuous"]
    assert (
        control["first_correlated_sample"],
        control["first_threshold_sample"],
        control["lead_samples"],
    ) == (19, 46, 27)
    assert control["verification"] == "LAB_VERIFIED"
    for name in ("missing_drive_temperature", "missing_smart", "silent_tick"):
        case = cases[name]
        assert case["verification"] == "HOLD"
        assert case["terminal_recovery_streak"] == 1
        assert case["evidence_gaps"]
        assert any(
            frame["mission_control"].get("reliability", {}).get("evidence_gap")
            for frame in case["black_box_frames"]
        )
    assert cases["silent_tick"]["evidence_gaps"][0]["skipped_ticks"] == 1
    assert cases["fresh_window_after_gap"]["verification"] == "LAB_VERIFIED"
    assert cases["fresh_window_after_gap"]["terminal_recovery_streak"] == 3
    assert cases["pre_diagnosis_gap"]["verification"] == "INDETERMINATE"
    assert cases["pre_diagnosis_gap"]["incident"] is None
    assert all(
        not (case["control_authority"] or case["field_eligible"])
        for case in cases.values()
    )


def test_invalid_clocks_are_not_samples():
    rows = cooling_evidence_gap_report()["recordings"]["continuous"]
    for tick in (True, rows[-2]["tick"], rows[-2]["tick"] - 1):
        with pytest.raises(ValueError, match="ticks must increase"):
            replay_timed_cooling([*rows[:-1], {**rows[-1], "tick": tick}])


def test_observed_smart_regression_survives_a_partial_sample():
    rows = cooling_evidence_gap_report()["recordings"]["fresh_window_after_gap"]
    partial = next(row for row in rows if row["metrics"]["drive.temperature_c"] is None)
    partial["metrics"]["drive.smart_reallocated"] = 1
    result = replay_timed_cooling(rows)
    assert result["verification"] == "HOLD"
    assert result["terminal_criteria"]["unrelated_signals_stable"] is False


def test_coverage_links_and_evidence_are_reproducible():
    report = cooling_evidence_gap_report()
    expected = ROOT / "docs/evidence/aegis-cooling-evidence-gaps-v1.json"
    assert report == json.loads(expected.read_text())
    matrix = coverage_matrix(rehearse_recovery_paths())
    assert matrix["total"] == matrix["trusted"] == 8
    assert not matrix["contract_errors"]
    codes = {row["code"]: row for row in matrix["entries"]}
    for code, names in report["coverage_links"].items():
        assert codes[code]["verification"]["machine_verifiable"]
        assert set(names) <= report["scenarios"].keys()
    summary = cooling_evidence_gap_summary()
    assert summary["simulation"] is True and summary["held_verdict"] == "HOLD"
    assert (
        "Recovery With Missing Evidence"
        in (ROOT / "truepanel/web/static/reliability-view.js").read_text()
    )
