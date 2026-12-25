"""Keep the daily records and write up a month from them."""

from __future__ import annotations

import calendar
import json
import logging
import re
import threading
import time
from collections import OrderedDict
from collections.abc import Callable, Iterator, Mapping
from datetime import date, datetime
from pathlib import Path
from typing import Any

from truepanel.flight_recorder import DEFAULT_PATH as FLIGHT_LOG
from truepanel.loadmaster.state import write_json_atomic

from .days import local_day, merge, summarise

LOGGER = logging.getLogger("truepanel.logbook")
DAYS_PATH = Path("/var/lib/truepanel/logbook/days.json")
KEEP_DAYS = 3 * 366
UPDATE_SECONDS = 6 * 3600
_MONTH = re.compile(r"^\d{4}-(0[1-9]|1[0-2])$")
_MESSAGE = re.compile(r"\bmessage=(.*)$")


def _json_lines(path: Path) -> Iterator[dict[str, Any]]:
    try:
        with path.open(encoding="utf-8", errors="replace") as handle:
            for line in handle:
                try:
                    entry = json.loads(line)
                except ValueError:
                    continue
                if isinstance(entry, dict):
                    yield entry
    except OSError:
        return


class Logbook:
    def __init__(
        self,
        config: Mapping[str, Any] | None,
        *,
        days_path: Path = DAYS_PATH,
        flight_log: Path | str = FLIGHT_LOG,
        bay_map: Callable[[], Mapping[str, int]] | None = None,
        clock: Callable[[], float] = time.time,
    ) -> None:
        config = config or {}
        history = config.get("history") or {}
        self.telemetry = Path(
            history.get("path") or "/var/lib/truepanel/history/telemetry.jsonl"
        )
        loadmaster = config.get("loadmaster") or {}
        self.activity = (
            Path(loadmaster.get("state_dir") or "/var/lib/truepanel/loadmaster")
            / "activity.jsonl"
        )
        self.uses_loadmaster = loadmaster.get("enabled") is True
        self.days_path = days_path
        self.flight_log = Path(flight_log)
        self.bay_map = bay_map or dict
        self.clock = clock
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    # -------------------------------------------------------- daily records

    def _kept(self) -> dict[str, dict[str, Any]]:
        try:
            days = json.loads(self.days_path.read_text(encoding="utf-8"))["days"]
            return {k: v for k, v in days.items() if isinstance(v, dict)}
        except FileNotFoundError:
            return {}
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            # Keep the damaged file for a look; never overwrite years of days.
            damaged = self.days_path.with_suffix(".damaged.json")
            LOGGER.warning("Logbook records were unreadable; moved to %s", damaged)
            try:
                self.days_path.replace(damaged)
            except OSError:
                pass
            return {}

    def update(self) -> dict[str, dict[str, Any]]:
        """Fold the current readings into the kept days and return them all."""
        with self._lock:
            try:
                bays = self.bay_map()
            except Exception:  # noqa: BLE001 - bay numbers are a nicety
                bays = {}
            kept = self._kept()
            days = merge(kept, summarise(_json_lines(self.telemetry), bays))
            days = {name: days[name] for name in sorted(days)[-KEEP_DAYS:]}
            if days != kept:
                try:
                    write_json_atomic(self.days_path, {"schema": 1, "days": days})
                except OSError as error:
                    LOGGER.warning("Could not save the logbook: %s", error)
            return days

    def _run(self) -> None:
        delay = 60.0
        while not self._stop.wait(delay):
            delay = UPDATE_SECONDS
            try:
                self.update()
            except Exception:  # noqa: BLE001 - try again next time
                LOGGER.exception("Logbook update failed")

    def start(self) -> None:
        if self._thread is None:
            self._thread = threading.Thread(target=self._run, name="logbook", daemon=True)
            self._thread.start()

    def stop(self) -> None:
        self._stop.set()

    # --------------------------------------------------------------- a month

    def _alerts(self, month: str) -> list[dict[str, Any]]:
        """Alerts in the month, one row per message, newest last."""
        rows: OrderedDict[tuple[str, str], dict[str, Any]] = OrderedDict()
        rotated = sorted(
            self.flight_log.parent.glob(self.flight_log.name + ".*"),
            key=lambda p: -int(p.suffix[1:]) if p.suffix[1:].isdigit() else 0,
        )
        for path in [*rotated, self.flight_log]:
            try:
                handle = path.open(encoding="utf-8", errors="replace")
            except OSError:
                continue
            with handle:
                for line in handle:
                    fields = [f.strip() for f in line.rstrip("\n").split(" | ", 3)]
                    if len(fields) != 4 or fields[2] != "ALERT":
                        continue
                    try:
                        moment = datetime.fromisoformat(fields[0]).timestamp()
                    except ValueError:
                        continue
                    day = local_day(moment)
                    if not day.startswith(month):
                        continue
                    found = _MESSAGE.search(fields[3])
                    message = (found.group(1) if found else fields[3]).strip()
                    row = rows.setdefault(
                        (fields[1], message),
                        {"message": message, "critical": fields[1] == "CRITICAL",
                         "count": 0, "first": day},
                    )
                    row["count"] += 1
                    row["last"] = day
        return sorted(rows.values(), key=lambda r: (not r["critical"], r["first"]))

    def _backups(self, month: str) -> dict[str, Any] | None:
        if not self.uses_loadmaster:
            return None
        drives: dict[str, dict[str, Any]] = {}
        for path in (self.activity.with_suffix(".jsonl.1"), self.activity):
            for entry in _json_lines(path):
                if entry.get("kind") != "run":
                    continue
                try:
                    day = local_day(float(entry.get("time")))
                except (TypeError, ValueError, OverflowError, OSError):
                    continue
                if not day.startswith(month):
                    continue
                summary = entry.get("summary") or {}
                drive = drives.setdefault(
                    str(entry.get("drive") or "USB drive"),
                    {"runs": 0, "files": 0, "bytes": 0, "failed": 0},
                )
                drive["runs"] += 1
                drive["last"] = day
                drive["files"] += int(summary.get("to_usb_files") or 0)
                drive["bytes"] += int(summary.get("copied_bytes") or 0)
                drive["failed"] += int(summary.get("failed_files") or 0)
        return {"drives": [{"name": n, **d} for n, d in sorted(drives.items())]}

    def month(self, month: str | None = None) -> dict[str, Any]:
        today = datetime.fromtimestamp(self.clock()).date()
        month = month or today.strftime("%Y-%m")
        if not _MONTH.match(month):
            raise ValueError("month must look like 2026-12.")
        days = self.update()
        chosen = {name: day for name, day in days.items() if name.startswith(month)}
        year, number = (int(part) for part in month.split("-"))
        length = calendar.monthrange(year, number)[1]
        rows = [
            {"day": f"{month}-{n:02d}", **chosen.get(f"{month}-{n:02d}", {})}
            for n in range(1, length + 1)
            if date(year, number, n) <= today
        ]

        result: dict[str, Any] = {
            "month": month,
            "months": sorted({name[:7] for name in days} | {today.strftime("%Y-%m")}),
            "in_progress": month == today.strftime("%Y-%m"),
            "days": rows,
            "recorded_days": len(chosen),
            "alerts": self._alerts(month),
            "backups": self._backups(month),
        }
        if not chosen:
            return result

        # Judged from the first day on record, so a new install isn't marked
        # down for the days before it existed.
        first = date.fromisoformat(min(days))
        possible = 0.0
        for row in rows:
            if date.fromisoformat(row["day"]) < first:
                continue
            possible += (
                (self.clock() - datetime.combine(today, datetime.min.time()).timestamp())
                if row["day"] == today.isoformat()
                else 86400
            )
        watched = sum(day.get("watched", 0) for day in chosen.values())
        result["watched_percent"] = (
            round(min(100.0, 100 * watched / possible), 1) if possible else None
        )
        hot = max(
            ((day.get("temp", 0), name, day) for name, day in chosen.items()),
            key=lambda item: item[0],
        )
        if hot[0]:
            result["hottest"] = {
                "temp": hot[0],
                "day": hot[1],
                "bay": hot[2].get("temp_bay"),
                "drive": hot[2].get("temp_drive"),
            }
        pools: dict[str, dict[str, float]] = {}
        for name in sorted(chosen):
            for pool, used in (chosen[name].get("pools") or {}).items():
                pools.setdefault(pool, {"start": used["start"]})["end"] = used["end"]
        # Only the fullest pool is recorded each minute, so report the last one.
        if pools:
            last = max(
                pools, key=lambda p: max(n for n in chosen if p in (chosen[n].get("pools") or {}))
            )
            result["storage"] = {"pool": last, **pools[last]}
        result["network"] = {
            "down": sum(day.get("down", 0) for day in chosen.values()),
            "up": sum(day.get("up", 0) for day in chosen.values()),
        }
        result["scrubs"] = sum(1 for d in chosen.values() if d.get("scrub_running"))
        result["rebuilt"] = any(d.get("resilver_running") for d in chosen.values())
        result["drive_warnings"] = max(d.get("smart", 0) for d in chosen.values())
        return result


__all__ = ["DAYS_PATH", "Logbook"]
