"""Monthly logbook: daily records, a month's write-up, and its page."""

from __future__ import annotations

import http.client
import json
import threading
from datetime import datetime, timezone

import pytest

from truepanel.guidance.sessions import RecoverySessionStore
from truepanel.logbook import Logbook
from truepanel.logbook.days import merge, summarise
from truepanel.web import pathfinder_server


def at(day, hour=0, minute=0, month=12):
    return datetime(2026, month, day, hour, minute).timestamp()


def sample(moment, **values):
    return {
        "timestamp": moment, "cpu_percent": 10, "hottest_temp": 40,
        "hottest_drive": "sdc", "pool_name": "HDDs", "pool_capacity": 70,
        "network_download": 1000, "network_upload": 0, **values,
    }


def day_of(day, minutes=1440, **values):
    return [sample(at(day) + 60 * n, **values) for n in range(minutes)]


@pytest.fixture
def book(tmp_path):
    config = {
        "history": {"path": str(tmp_path / "telemetry.jsonl")},
        "loadmaster": {"enabled": True, "state_dir": str(tmp_path)},
    }

    def write(samples):
        (tmp_path / "telemetry.jsonl").write_text(
            "".join(json.dumps(s) + "\n" for s in samples) + "not json\n"
        )

    made = Logbook(
        config,
        days_path=tmp_path / "book/days.json",
        flight_log=tmp_path / "flight.log",
        bay_map=lambda: {"sdc": 3},
        clock=lambda: at(4),
    )
    made.write, made.root = write, tmp_path
    return made


def test_a_month_is_written_up(book):
    book.write(
        day_of(1)
        + day_of(2, minutes=720, hottest_temp=48, pool_capacity=72, scrub_running=True)
    )
    month = book.month("2026-12")
    assert month["recorded_days"] == 2
    assert month["hottest"] == {"temp": 48, "day": "2026-12-02", "bay": 3, "drive": "sdc"}
    assert month["storage"] == {"pool": "HDDs", "start": 70, "end": 72}
    assert month["scrubs"] == 1 and month["rebuilt"] is False
    # One and a half days watched out of the three so far.
    assert month["watched_percent"] == pytest.approx(50, abs=0.2)
    assert month["in_progress"] is True
    assert [row["day"][-2:] for row in month["days"]] == ["01", "02", "03", "04"]


def test_days_outlive_the_raw_readings(book):
    book.write(day_of(1))
    book.update()
    # The oldest day is now half pruned, and then gone.
    book.write(day_of(1)[700:])
    assert book.update()["2026-12-01"]["samples"] == 1440
    book.write([])
    assert book.update()["2026-12-01"]["samples"] == 1440


def test_today_keeps_growing():
    first = summarise(day_of(1, minutes=10))
    later = summarise(day_of(1, minutes=20))
    assert merge(first, later)["2026-12-01"]["samples"] == 20


def test_gaps_do_not_count_as_watched():
    days = summarise([sample(at(1)), sample(at(1, 1)), sample(at(1, 1, 1))])
    assert days["2026-12-01"]["watched"] == 60
    assert days["2026-12-01"]["down"] == 60_000


def test_alerts_are_grouped_and_read_from_rotated_logs(book):
    def line(day, severity, message, category="ALERT"):
        stamp = datetime.fromtimestamp(at(day, 12), timezone.utc).isoformat()
        return f"{stamp} | {severity:<8} | {category:<8} | event_id=x message={message}\n"

    (book.root / "flight.log.1").write_text(line(1, "WARNING", "Fan slow"))
    (book.root / "flight.log").write_text(
        line(2, "WARNING", "Fan slow")
        + line(3, "CRITICAL", "Pool HDDs DEGRADED")
        + line(3, "WARNING", "tone", category="BUZZER")
        + "garbage\n"
    )
    book.write(day_of(1, minutes=5))
    alerts = book.month("2026-12")["alerts"]
    assert [(a["message"], a["count"]) for a in alerts] == [
        ("Pool HDDs DEGRADED", 1),
        ("Fan slow", 2),
    ]
    assert alerts[1]["first"] == "2026-12-01" and alerts[1]["last"] == "2026-12-02"


def test_usb_backups(book):
    run = {"kind": "run", "drive": "TV A-M", "summary": {"to_usb_files": 4, "copied_bytes": 9}}
    (book.root / "activity.jsonl").write_text(
        json.dumps({**run, "time": at(2)}) + "\n"
        + json.dumps({**run, "time": at(20, month=11)}) + "\n"
        + json.dumps({**run, "time": "bad"}) + "\n"
    )
    book.write(day_of(1, minutes=5))
    assert book.month("2026-12")["backups"]["drives"] == [
        {"name": "TV A-M", "runs": 1, "files": 4, "bytes": 9, "failed": 0, "last": "2026-12-02"}
    ]


def test_damaged_records_are_set_aside_not_overwritten(book):
    book.days_path.parent.mkdir()
    book.days_path.write_text("{oops")
    book.write(day_of(1, minutes=5))
    assert "2026-12-01" in book.update()
    assert book.days_path.with_suffix(".damaged.json").read_text() == "{oops"


def test_empty_month_and_bad_month(book):
    book.write([])
    month = book.month("2025-01")
    assert month["recorded_days"] == 0 and "watched_percent" not in month
    for bad in ("2026-13", "../etc", "2026"):
        with pytest.raises(ValueError):
            book.month(bad)


def test_page_and_api(tmp_path):
    class Snapshots:
        config = {"history": {"path": str(tmp_path / "none.jsonl")}}

        def status(self):
            return {}

    server = pathfinder_server.MissionControlServer(
        ("127.0.0.1", 0),
        snapshot_service=Snapshots(),
        recovery_session_store=RecoverySessionStore(None),
        bay_mirror_provider=object(),
        lifeline_identify_service=object(),
        config_path=tmp_path / "truepanel.yaml",
    )
    server.logbook.days_path = tmp_path / "days.json"
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        def get(path):
            connection = http.client.HTTPConnection(*server.server_address, timeout=5)
            connection.request("GET", path)
            response = connection.getresponse()
            return response.status, response.read()

        assert b"<title>Logbook" in get("/logbook")[1]
        assert get("/api/v1/logbook")[0] == 200
        assert get("/api/v1/logbook?month=nope")[0] == 400
    finally:
        server.shutdown()
        server.server_close()
