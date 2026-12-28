"""Records must outlive the fresh /var/lib of a TrueNAS update."""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def _can_mount() -> bool:
    return (
        shutil.which("unshare") is not None
        and subprocess.run(["unshare", "-m", "true"], capture_output=True).returncode
        == 0
    )


@pytest.fixture
def box(tmp_path):
    root = tmp_path / "TruePanel"
    root.mkdir()
    shutil.copy(ROOT / "start-truepanel.sh", root)
    (root / "truepanel.py").touch()
    (root / "truepanel.yaml").touch()
    state = tmp_path / "var"
    (state / "loadmaster").mkdir(parents=True)
    (state / "loadmaster/record").write_text("synced")

    def start(then="true", **extra):
        env = {
            **os.environ,
            "TRUEPANEL_SYSTEMD_DIR": str(tmp_path / "systemd"),
            "TRUEPANEL_ENV_DIR": str(tmp_path / "default"),
            "TRUEPANEL_SKIP_SYSTEMCTL": "true",
            "TRUEPANEL_STATE_DIR": str(state),
            "TRUEPANEL_DURABLE_DIR": str(tmp_path / "TruePanel-data"),
            **extra,
        }
        script = f"bash {root}/start-truepanel.sh && {then}"
        prefix = ["unshare", "-m"] if _can_mount() else []
        return subprocess.run(
            [*prefix, "bash", "-c", script], env=env, capture_output=True, text=True
        )

    return tmp_path, state, start


@pytest.mark.skipif(not _can_mount(), reason="needs permission to mount")
def test_records_move_once_and_survive_a_fresh_system(box):
    tmp, state, start = box
    data = tmp / "TruePanel-data"
    first = start(f"echo new > {state}/loadmaster/later")
    assert first.returncode == 0, first.stderr
    assert (data / "loadmaster/record").read_text() == "synced"
    assert (data / "loadmaster/later").read_text() == "new\n"

    # A system update: /var/lib starts empty.
    shutil.rmtree(state)
    second = start(f"cat {state}/loadmaster/record")
    assert second.returncode == 0, second.stderr
    assert "synced" in second.stdout
    assert "Moved" not in second.stdout

    # Starting twice in one boot doesn't stack mounts.
    twice = start(
        f"bash {tmp}/TruePanel/start-truepanel.sh && grep -c ' {state} ' /proc/mounts"
    )
    assert twice.stdout.strip().endswith("1")


def test_a_storage_problem_never_blocks_startup(box):
    tmp, _state, start = box
    (tmp / "file").touch()
    result = start(TRUEPANEL_DURABLE_DIR=str(tmp / "file/data"))
    assert result.returncode == 0
    assert "WARNING" in result.stderr
    assert (tmp / "systemd/truepanel.service").is_file()
