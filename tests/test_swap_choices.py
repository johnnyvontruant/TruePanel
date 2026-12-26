"""Telling the new drive from a USB backup drive before "Replace"."""

from __future__ import annotations

import json
import subprocess

import pytest
from test_fault_view import _build_model, _fixture

from truepanel.lifeline.swap_choices import SwapChoiceProvider, parse_swap_choices
from truepanel.web.snapshot import SnapshotService

TB8 = 8001563222016


def node(name, kind="disk", parent=None, **extra):
    return {"name": name, "pkname": parent, "type": kind, "size": TB8, **extra}


POOL = node("sda", tran="sata", model="ST8000NE001-2M71", serial="XXXXAAA1")
POOL_PART = node("sda1", "part", "sda", fstype="zfs_member", label="tank")
NEW = node("sdc", tran="sata", model="WDC WD80EFPX-68C4ZN0", serial="WD-0000NEW1")
USB = node("sde", tran="usb", model="CT8000X10SSD9", serial="00000000USB1")
USB_EFI = {**node("sde1", "part", "sde", fstype="vfat", label="EFI"), "size": 2**27}
USB_DATA = node("sde2", "part", "sde", fstype="exfat", label="Movies T-Z")


def listing(*nodes):
    return json.dumps({"blockdevices": list(nodes)})


FLAT = listing(POOL, POOL_PART, NEW, USB, USB_EFI, USB_DATA)
NESTED = listing(
    {**POOL, "children": [POOL_PART]}, NEW, {**USB, "children": [USB_EFI, USB_DATA]}
)


@pytest.mark.parametrize("text", [FLAT, NESTED])
def test_new_drive_and_usb_backup_are_told_apart(text):
    new, usb = parse_swap_choices(text)
    assert (new["device"], new["usb"], new["blank"]) == ("sdc", False, True)
    assert new["serial_last4"] == "NEW1"
    assert (usb["device"], usb["usb"], usb["blank"]) == ("sde", True, False)
    assert usb["label"] == "Movies T-Z"


def test_unreadable_listing_is_unknown_not_empty_and_is_cached():
    calls = []

    def broken():
        calls.append(1)
        raise subprocess.TimeoutExpired("lsblk", 10)

    now = [0.0]
    provider = SwapChoiceProvider(broken, lambda: now[0])
    assert provider.snapshot() == {"available": False, "disks": []}
    provider.snapshot()
    assert len(calls) == 1
    now[0] = 6.0
    provider.snapshot()
    assert len(calls) == 2
    assert SwapChoiceProvider(lambda: "nonsense").snapshot()["available"] is False


def test_status_only_lists_disks_while_a_pool_needs_one():
    service = SnapshotService.__new__(SnapshotService)
    service.swap_choice_provider = SwapChoiceProvider(lambda: FLAT)
    healthy = {"storage": {"pools": [{"health": "ONLINE"}]}, "operator_guidance": []}
    assert service._with_swap_choices(healthy) is healthy
    degraded = {"storage": {"pools": [{"health": "DEGRADED"}]}}
    result = service._with_swap_choices(degraded)
    assert len(result["storage"]["swap_choices"]["disks"]) == 2
    assert "swap_choices" not in degraded["storage"]


def steps(*nodes, available=True):
    payload = _fixture()
    payload["storage"]["swap_choices"] = {
        "available": available,
        "disks": parse_swap_choices(listing(*nodes)),
    }
    return {step["key"]: step for step in _build_model(payload)["steps"]}


def test_guide_stops_for_a_plugged_in_usb_drive():
    guide = steps(POOL, POOL_PART, NEW, USB, USB_EFI, USB_DATA)
    replace = guide["replace"]
    assert "Eject Movies T-Z" in replace["body"]
    assert "WD Red Plus 8 TB, serial ending NEW1" in replace["body"]
    # The letter can change once the USB drive is gone, so it isn't given yet.
    assert "sdc" not in replace["body"]
    assert "would erase your backup" in replace["warn"]
    assert "Eject Movies T-Z in Load Master first." in guide["swap"]["body"]


def test_guide_names_the_one_new_drive():
    replace = steps(POOL, POOL_PART, NEW)["replace"]
    assert "pick sdc, the WD Red Plus 8 TB, serial ending NEW1" in replace["body"]
    assert "Add VDEV" in replace["body"]
    assert "Force" in replace["warn"]


def test_guide_never_guesses():
    second = node("sdf", tran="sata", model="ST8000VN004", serial="YYYYNEW2")
    both = steps(NEW, second)["replace"]["body"]
    assert "more than one empty drive" in both
    assert "NEW1" in both and "NEW2" in both

    used = steps(NEW, node("sdc1", "part", "sdc", fstype="ntfs"))["replace"]["body"]
    assert "already something on it" in used

    small = steps({**NEW, "size": 4 * 10**12})["replace"]["body"]
    assert "doesn't see an empty drive that's big enough" in small

    unknown = steps(available=False)["replace"]["body"]
    assert "Unplug any USB drives first" in unknown
