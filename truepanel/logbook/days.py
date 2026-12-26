"""Boil a day of readings down to a few numbers worth keeping.

Raw readings are deleted after ``history.retention_days`` (30 by default),
so the logbook keeps one small record per day instead. All days are local
days, because that is how people remember them.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from datetime import datetime
from typing import Any

# A longer silence than this means TruePanel wasn't watching.
MAX_GAP_SECONDS = 300


def _number(value: Any) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return float(value)


def local_day(timestamp: float) -> str:
    return datetime.fromtimestamp(timestamp).strftime("%Y-%m-%d")


def summarise(
    samples: Iterable[Mapping[str, Any]], bays: Mapping[str, int] | None = None
) -> dict[str, dict[str, Any]]:
    """Group raw telemetry samples into one record per day."""
    bays = bays or {}
    days: dict[str, dict[str, Any]] = {}
    previous: float | None = None
    for sample in samples:
        moment = _number(sample.get("timestamp"))
        if moment is None or moment <= 0:
            continue
        name = local_day(moment)
        day = days.setdefault(
            name,
            {"samples": 0, "watched": 0.0, "cpu_total": 0.0, "pools": {},
             "down": 0.0, "up": 0.0, "smart": 0},
        )
        day["samples"] += 1
        step = 0.0
        if previous is not None and 0 < moment - previous <= MAX_GAP_SECONDS:
            step = moment - previous
        previous = moment
        day["watched"] += step
        day["cpu_total"] += _number(sample.get("cpu_percent")) or 0.0
        day["down"] += (_number(sample.get("network_download")) or 0.0) * step
        day["up"] += (_number(sample.get("network_upload")) or 0.0) * step
        day["smart"] = max(
            day["smart"], int(_number(sample.get("smart_problem_count")) or 0)
        )
        temp = _number(sample.get("hottest_temp")) or 0.0
        if temp > day.get("temp", 0.0):
            drive = str(sample.get("hottest_drive") or "")
            day["temp"], day["temp_drive"] = temp, drive
            day["temp_bay"] = bays.get(drive)
        pool = str(sample.get("pool_name") or "")
        if pool:
            used = _number(sample.get("pool_capacity")) or 0.0
            first = day["pools"].get(pool, {}).get("start", used)
            day["pools"][pool] = {"start": first, "end": used}
        for flag in ("scrub_running", "resilver_running"):
            if sample.get(flag) is True:
                day[flag] = True
    for day in days.values():
        day["cpu"] = round(day.pop("cpu_total") / day["samples"], 1)
        day["watched"] = round(day["watched"])
        day["down"], day["up"] = round(day["down"]), round(day["up"])
    return days


def merge(
    kept: Mapping[str, Mapping[str, Any]], fresh: Mapping[str, Mapping[str, Any]]
) -> dict[str, dict[str, Any]]:
    """Take a day's new record unless the kept one saw more of that day.

    Raw readings disappear from the oldest day first, so re-reading that day
    later sees less of it. The fuller record wins.
    """
    result = {name: dict(day) for name, day in kept.items()}
    for name, day in fresh.items():
        if day["samples"] >= int(result.get(name, {}).get("samples") or 0):
            result[name] = dict(day)
    return result


__all__ = ["local_day", "merge", "summarise"]
