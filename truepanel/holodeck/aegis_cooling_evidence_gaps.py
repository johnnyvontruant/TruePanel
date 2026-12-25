"""Bounded evidence-gap regressions for the shared cooling recovery."""

import json
import sys
from functools import lru_cache

from .aegis_measured_recovery import measured_recovery_report, replay_timed_cooling


def cooling_evidence_gap_report() -> dict:
    rows = measured_recovery_report()["recordings"]["recovered"]

    def at(*, remove=None, key=None, tick=None, recovery=0, limit=None):
        values = [*rows[:limit], *([rows[-1]] * recovery)]
        return [
            {
                "tick": index,
                "metrics": {**row, key: None} if index == tick else row.copy(),
            }
            for index, row in enumerate(values)
            if index != remove
        ]

    last = len(rows) - 1
    recordings = {
        "continuous": at(),
        "missing_drive_temperature": at(tick=last - 1, key="drive.temperature_c"),
        "missing_smart": at(tick=last - 1, key="drive.smart_reallocated"),
        "silent_tick": at(remove=last - 1),
        "fresh_window_after_gap": at(
            tick=last - 1, key="drive.temperature_c", recovery=2
        ),
        "pre_diagnosis_gap": at(tick=18, key="fan.rpm", limit=21),
    }
    scenarios = {
        name: replay_timed_cooling(timeline) for name, timeline in recordings.items()
    }
    return {
        "schema": "truepanel.holodeck.cooling-evidence-gaps/v1",
        "simulation": True,
        "coverage_links": {
            "cooling.fan_stall": ["silent_tick", "pre_diagnosis_gap"],
            "thermal.high_temperature": [
                "missing_drive_temperature",
                "fresh_window_after_gap",
            ],
            "storage.smart_warning": ["missing_smart"],
        },
        "recordings": recordings,
        "scenarios": scenarios,
    }


@lru_cache(maxsize=1)
def cooling_evidence_gap_summary() -> dict:
    report = cooling_evidence_gap_report()
    held = report["scenarios"]["missing_drive_temperature"]
    recovered = report["scenarios"]["fresh_window_after_gap"]
    return {
        "simulation": True,
        "held_verdict": held["verification"],
        "missing_signals": held["evidence_gaps"][0]["missing_signals"],
        "hold_streak": held["terminal_recovery_streak"],
        "recovery_streak": recovered["terminal_recovery_streak"],
        "required_streak": held["required_recovery_streak"],
        "recovery_verdict": recovered["verification"],
    }


if __name__ == "__main__":
    json.dump(
        cooling_evidence_gap_report(), sys.stdout, sort_keys=True, separators=(",", ":")
    )
    print()
