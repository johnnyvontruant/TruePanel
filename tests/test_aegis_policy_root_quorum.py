from __future__ import annotations

import copy
import json
from pathlib import Path

from truepanel.aegis.policy_root_quorum import (
    STATUS_HOLD,
    STATUS_REHEARSED,
    evaluate_policy_root_quorum,
)
from truepanel.holodeck.aegis_independent_policy_witness import (
    _external_receipt,
    export_signed_policy_witness_bundle,
)
from truepanel.holodeck.aegis_policy_root_quorum import (
    _fixture,
    export_policy_root_quorum_bundle,
    run_policy_root_quorum_checkride,
)

ROOT = Path(__file__).resolve().parents[1]
SUBJECT = ROOT / "docs/evidence/aegis-staging-commissioning-dossier-checkride-v1.json"
CHECKRIDE = ROOT / "docs/evidence/aegis-policy-root-quorum-checkride-v1.json"


def test_real_three_of_five_bundle_verifies_and_destroys_private_keys(tmp_path):
    external = tmp_path / "external.json"
    external.write_text(json.dumps(_external_receipt(SUBJECT.read_bytes())))
    policy_bundle = tmp_path / "policy"
    export_signed_policy_witness_bundle(external, SUBJECT, policy_bundle)
    ceremony = tmp_path / "ceremony"
    receipt = export_policy_root_quorum_bundle(
        policy_bundle / "policy-root-v2.json", ceremony
    )
    assert receipt["status"] == STATUS_REHEARSED
    assert receipt["authorized_signers"] == 5
    assert receipt["threshold"] == receipt["valid_unique_signers"] == 3
    assert len(list(ceremony.glob("*-public.pem"))) == 5
    assert not list(ceremony.glob("*-private.pem"))


def test_quorum_is_unique_authorized_and_fail_closed():
    root, manifest, _, signatures = _fixture()
    assert (
        evaluate_policy_root_quorum(
            manifest=manifest,
            root_v2=root,
            signatures=signatures,
            predecessor_status="POLICY_ROOT_ROTATION_REHEARSED",
        )["status"]
        == STATUS_REHEARSED
    )
    duplicate = [signatures[0], signatures[1], signatures[1]]
    held = evaluate_policy_root_quorum(
        manifest=manifest,
        root_v2=root,
        signatures=duplicate,
        predecessor_status="POLICY_ROOT_ROTATION_REHEARSED",
    )
    assert held["status"] == STATUS_HOLD
    assert {"DuplicateSigner", "QuorumUnsatisfied"} <= set(held["errors"])

    changed = copy.deepcopy(manifest)
    changed["threshold"] = 2
    held = evaluate_policy_root_quorum(
        manifest=changed,
        root_v2=root,
        signatures=signatures,
        predecessor_status="POLICY_ROOT_ROTATION_REHEARSED",
    )
    assert held["status"] == STATUS_HOLD
    assert "ThresholdPolicyInvalid" in held["errors"]


def test_checkride_is_deterministic_correlated_and_preserves_cooling_proof():
    result = run_policy_root_quorum_checkride()
    assert result == json.loads(CHECKRIDE.read_bytes())
    measurements = result["measurements"]
    assert measurements["scenario_count"] == 12
    assert measurements["pass_count"] == 1
    assert measurements["hold_count"] == 11
    assert measurements["coverage_total"] == measurements["coverage_trusted"] == 158
    assert measurements["authorized_signers"] == 5
    assert measurements["approval_threshold"] == 3
    assert measurements["separately_operated_custodians"] == 0
    assert measurements["independent_alert_reduction_percent"] == 89
    assert measurements["lead_samples"] == 27
    assert measurements["unsafe_recoveries"] == 0


def test_ci_mobile_hangar_and_prior_art_contracts():
    workflow = (ROOT / ".github/workflows/ci.yml").read_text()
    ui = (ROOT / "truepanel/web/static/reliability-view.js").read_text()
    report = (ROOT / "docs/AEGIS_POLICY_ROOT_QUORUM.md").read_text()
    registry = (ROOT / "truepanel/hangar/registry.json").read_text()
    assert "policy-root-quorum:" in workflow
    assert "Policy Root Quorum" in ui and "158 / 158 COVERED" in ui
    assert "@media(max-width:760px)" in ui
    assert "TP-EXP-0086" in registry
    for term in ("TUF", "Sigstore", "Uptane", "RSTUF", "Apache-2.0", "no third-party"):
        assert term in report
