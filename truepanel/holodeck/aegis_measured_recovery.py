"""Replay synthetic telemetry through the real detector and recovery verifiers."""

from __future__ import annotations

import json
import math
import sys
from collections.abc import Mapping, Sequence
from functools import lru_cache

from truepanel.aegis.correlation import correlate_incident
from truepanel.aegis.coverage import coverage_matrix
from truepanel.aegis.recovery_rehearsal_receipt import canonical_sha256
from truepanel.aegis.rehearsal import rehearse_recovery_paths
from truepanel.guidance.recovery import verification_for_card
from truepanel.history.black_box import BlackBoxFrame
from truepanel.oracle import OracleEngine

from .aegis_calibration import ambient_temperature_rise, workload_temperature_rise
from .oracle_lab import fan_bearing_degradation

_KEYS = (
    "fan.pwm",
    "fan.rpm",
    "drive.temperature_c",
    "cpu.temperature_c",
    "drive.smart_reallocated",
    "network.link_mbps",
)
_CAUSE = "aegis:shared-cooling"
_REQUIRED_STREAK = 3


def _verifier(code: str, evidence: dict) -> str:
    card = {"code": code, "runtime": {"phase": "verify", "evidence": evidence}}
    return verification_for_card(card)["status"]


def replay_synthetic_cooling(rows: Sequence[Mapping[str, float]]) -> dict:
    """Run only fixed-schema, unit-cadence lab samples; no declared verdicts enter."""
    if not 12 <= len(rows) <= 600 or any(
        not isinstance(row, Mapping)
        or set(row) != set(_KEYS)
        or any(
            type(v) not in (int, float) or not math.isfinite(v) for v in row.values()
        )
        for row in rows
    ):
        raise ValueError("expected 12–600 complete finite synthetic telemetry samples")

    oracle = OracleEngine()
    detection = threshold = None
    independent_codes: set[str] = set()
    evidence = []
    streak = 0
    previous = diagnosis = None
    guardrails = {key: rows[0][key] for key in _KEYS[-2:]}
    stable = True
    criteria: dict = {}
    for index, row in enumerate(rows):
        faults = ("fan.rpm",) if row["fan.rpm"] <= 300 else ()
        outlook = oracle.observe(
            timestamp=float(index), metrics=dict(row), hard_faults=faults
        )
        incident = correlate_incident([], outlook)
        raw = [
            code
            for code, active in (
                ("cooling.fan_stall", bool(faults)),
                ("thermal.drive_temperature_high", row["drive.temperature_c"] >= 42),
                ("thermal.cpu_temperature_high", row["cpu.temperature_c"] >= 70),
            )
            if active
        ]
        independent_codes.update(raw)
        stable = stable and all(row[key] == value for key, value in guardrails.items())
        if incident and incident["incident_id"] == _CAUSE and detection is None:
            detection, diagnosis = index, incident
            evidence.append(
                BlackBoxFrame.capture(
                    captured_at=float(index),
                    sequence=len(evidence),
                    telemetry=dict(row),
                    mission_control={"reliability": {"active_incident": incident}},
                ).as_dict()
            )
        if raw and threshold is None:
            threshold = index
            evidence.append(
                BlackBoxFrame.capture(
                    captured_at=float(index),
                    sequence=len(evidence),
                    telemetry=dict(row),
                    alerts=[{"code": code, "severity": "warning"} for code in raw],
                ).as_dict()
            )
        criteria = {
            "fan_delivery_restored": row["fan.rpm"] >= 1400 and row["fan.pwm"] <= 190,
            "dependent_temperatures_recovered": row["drive.temperature_c"] <= 38
            and row["cpu.temperature_c"] <= 52,
            "pathfinder_verifiers_passed": (
                _verifier("cooling.fan_stall", {"current_rpm": row["fan.rpm"]})
                == "passed"
                and _verifier(
                    "thermal.high_temperature",
                    {
                        "current_temperature_c": row["cpu.temperature_c"],
                        "recovery_threshold_c": 52,
                    },
                )
                == "passed"
            ),
            "unrelated_signals_stable": stable,
        }
        if detection is not None and index > detection and all(criteria.values()):
            streak += 1
        else:
            streak = 0
        previous = row

    verified = streak >= _REQUIRED_STREAK
    if diagnosis is not None and previous is not None:
        evidence.append(
            BlackBoxFrame.capture(
                captured_at=float(len(rows) - 1),
                sequence=len(evidence),
                telemetry=dict(previous),
                mission_control={
                    "reliability": {"recovery_verified": verified, "criteria": criteria}
                },
            ).as_dict()
        )
    return {
        "recording_sha256": canonical_sha256(list(rows)),
        "sample_count": len(rows),
        "first_correlated_sample": detection,
        "first_threshold_sample": threshold,
        "lead_samples": threshold - detection
        if threshold is not None and detection is not None
        else None,
        "independent_threshold_codes": sorted(independent_codes),
        "incident": diagnosis,
        "terminal_criteria": criteria,
        "terminal_recovery_streak": streak,
        "required_recovery_streak": _REQUIRED_STREAK,
        "verification": "LAB_VERIFIED"
        if verified
        else "HOLD"
        if diagnosis
        else "NO_SHARED_CAUSE",
        "black_box_frames": evidence,
        "field_eligible": False,
        "control_authority": False,
    }


def measured_recovery_report() -> dict:
    def series(scenario):
        return [
            dict(
                step.metrics,
                **{"drive.smart_reallocated": 0, "network.link_mbps": 1000},
            )
            for step in scenario.steps
        ]

    faulted = series(fan_bearing_degradation())
    for delta, row in enumerate(faulted[25:], start=1):
        row["cpu.temperature_c"] += delta * 0.5
    recovered = {**faulted[0], "fan.rpm": 1500, "fan.pwm": 180}
    warm = {**recovered, "drive.temperature_c": 43}
    unstable = {**recovered, "drive.smart_reallocated": 1}
    inputs = {
        "recovered": faulted + [warm, recovered, recovered, recovered],
        "thermal_lag": faulted + [warm, warm, warm],
        "transient_recovery": faulted + [recovered, recovered, warm],
        "unrelated_storage_regression": faulted + [unstable, unstable, unstable],
        "ambient_only": series(ambient_temperature_rise()),
        "workload_only": series(workload_temperature_rise()),
    }
    scenarios = {name: replay_synthetic_cooling(rows) for name, rows in inputs.items()}
    matrix = coverage_matrix(rehearse_recovery_paths())
    return {
        "schema": "truepanel.holodeck.measured-recovery/v1",
        "simulation": True,
        "scenarios": scenarios,
        "recordings": inputs,
        "matrix_summary": {
            field: matrix[field]
            for field in ("total", "trusted", "gaps", "contract_errors")
        },
        "coverage_links": {
            "cooling.fan_stall": ["recovered", "thermal_lag"],
            "thermal.high_temperature": ["recovered", "transient_recovery"],
        },
        "gaps": ["No opt-in field recording, independent review, or field calibration"],
    }


@lru_cache(maxsize=1)
def measured_recovery_summary() -> dict:
    report = measured_recovery_report()
    result = report["scenarios"]["recovered"]
    return {
        "simulation": True,
        "incident": result["incident"],
        "verification": result["verification"],
        "lead_samples": result["lead_samples"],
        "matrix_summary": report["matrix_summary"],
        "coverage_links": report["coverage_links"],
        "gaps": report["gaps"],
    }


if __name__ == "__main__":
    json.dump(
        measured_recovery_report(), sys.stdout, sort_keys=True, separators=(",", ":")
    )
    print()
