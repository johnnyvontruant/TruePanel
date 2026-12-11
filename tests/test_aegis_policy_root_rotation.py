from __future__ import annotations

import copy
import json
from pathlib import Path

from truepanel.aegis.policy_root_rotation import (
    STATUS_HOLD as PYTHON_HOLD,
)
from truepanel.aegis.policy_root_rotation import (
    STATUS_REHEARSED as PYTHON_REHEARSED,
)
from truepanel.aegis.policy_root_rotation import verify_policy_root_rotation
from truepanel.aegis.policy_root_rotation_consensus import (
    STATUS_HOLD,
    STATUS_REHEARSED,
    evaluate_policy_root_rotation_consensus,
)
from truepanel.aegis.policy_witness_consensus import (
    STATUS_REHEARSED as PREDECESSOR_REHEARSED,
)
from truepanel.holodeck.aegis_independent_policy_witness import (
    _external_receipt,
    export_signed_policy_witness_bundle,
)
from truepanel.holodeck.aegis_policy_root_rotation import (
    _fixture,
    _go_receipt,
    _python_receipt,
    run_policy_root_rotation_checkride,
)

ROOT = Path(__file__).resolve().parents[1]
SUBJECT = ROOT / "docs/evidence/aegis-staging-commissioning-dossier-checkride-v1.json"
CHECKRIDE = ROOT / "docs/evidence/aegis-policy-root-rotation-checkride-v1.json"


def test_real_four_signature_rotation_bundle_passes_and_destroys_private_keys(
    tmp_path,
):
    external_path = tmp_path / "external.json"
    external_path.write_text(json.dumps(_external_receipt(SUBJECT.read_bytes())))
    bundle = tmp_path / "bundle"
    predecessor = export_signed_policy_witness_bundle(external_path, SUBJECT, bundle)
    assert predecessor["status"] == "INDEPENDENT_POLICY_WITNESS_REHEARSED"
    assert not list(bundle.glob("*-private.pem"))

    receipt = verify_policy_root_rotation(
        policy_path=bundle / "policy.json",
        policy_signature_path=bundle / "policy.sig",
        root_v1_path=bundle / "policy-root-v1.json",
        root_v1_signature_path=bundle / "policy-root-v1.sig",
        root_v2_path=bundle / "policy-root-v2.json",
        root_v2_old_signature_path=bundle / "policy-root-v2-old.sig",
        root_v2_new_signature_path=bundle / "policy-root-v2-new.sig",
        old_public_key_path=bundle / "policy-root-public.pem",
        new_public_key_path=bundle / "policy-root-v2-public.pem",
        directory=tmp_path,
    )
    assert receipt["status"] == PYTHON_REHEARSED
    assert receipt["signature_verifications"] == 4
    assert receipt["active_key_sha256"] != receipt["revoked_key_sha256"]
    root_v2 = json.loads((bundle / "policy-root-v2.json").read_bytes())
    assert root_v2["active_key_sha256"] == receipt["active_key_sha256"]
    assert root_v2["revoked_key_sha256"] == receipt["revoked_key_sha256"]


def test_rotation_faults_and_cross_implementation_disagreement_hold():
    policy, root_v1, root_v2, old_key, new_key = _fixture()
    python = _python_receipt(policy, root_v1, root_v2, old_key, new_key)
    go = _go_receipt(python)
    predecessor = {
        "status": PREDECESSOR_REHEARSED,
        "policy_sha256": python["policy_sha256"],
    }
    assert python["status"] == PYTHON_REHEARSED
    assert (
        evaluate_policy_root_rotation_consensus(python, go, predecessor)["status"]
        == STATUS_REHEARSED
    )

    invalid = _python_receipt(
        policy,
        root_v1,
        root_v2,
        old_key,
        new_key,
        root_v2_old_signature_valid=False,
    )
    assert invalid["status"] == PYTHON_HOLD
    assert "PredecessorThresholdUnsatisfied" in invalid["errors"]

    changed = copy.deepcopy(go)
    changed["root_v2_sha256"] = "0" * 64
    held = evaluate_policy_root_rotation_consensus(python, changed, predecessor)
    assert held["status"] == STATUS_HOLD
    assert any(error.endswith("ConsensusFailure") for error in held["errors"])


def test_checkride_is_deterministic_correlated_and_preserves_cooling_proof():
    result = run_policy_root_rotation_checkride()
    assert result == json.loads(CHECKRIDE.read_bytes())
    measurements = result["measurements"]
    assert measurements["scenario_count"] == 12
    assert measurements["pass_count"] == 1
    assert measurements["hold_count"] == 11
    assert measurements["coverage_total"] == measurements["coverage_trusted"] == 146
    assert measurements["independent_implementations"] == 2
    assert measurements["separately_operated_custodians"] == 0
    assert measurements["signature_verifications"] == 4
    assert measurements["independent_alert_reduction_percent"] == 88
    assert measurements["lead_samples"] == 27
    assert measurements["unsafe_recoveries"] == 0
    assert all(
        not frame["black_box_frame"]["raw_signature_retained"]
        for frame in result["scenarios"]
    )


def test_go_oracle_is_stdlib_only_offline_and_replaceable():
    source = (
        ROOT / "development/interop/go-policy-root-rotation-oracle/main.go"
    ).read_text()
    module = (
        ROOT / "development/interop/go-policy-root-rotation-oracle/go.mod"
    ).read_text()
    for required in (
        '"crypto/ed25519"',
        '"crypto/x509"',
        '"encoding/json"',
        "ed25519.Verify",
        "predecessor-signature-corrupt",
        "successor-signature-corrupt",
        "revoked-key-active",
    ):
        assert required in source
    assert "net/http" not in source
    assert '"unsafe"' not in source
    assert "require" not in module


def test_ci_ui_hangar_and_prior_art_contracts():
    workflow = (ROOT / ".github/workflows/ci.yml").read_text()
    ui = (ROOT / "truepanel/web/static/reliability-view.js").read_text()
    report = (ROOT / "docs/AEGIS_POLICY_ROOT_ROTATION.md").read_text()
    registry = (ROOT / "truepanel/hangar/registry.json").read_text()
    assert "policy-root-rotation:" in workflow
    assert "go-policy-root-rotation-oracle" in workflow
    assert "Policy Root Rotation" in ui
    assert "146 / 146 COVERED" in ui
    assert "@media(max-width:760px)" in ui
    assert ".ag-coverage summary span{display:block" in ui
    assert "TP-EXP-0085" in registry
    for term in (
        "python-tuf",
        "Sigstore root-signing",
        "Witness policy",
        "SPIFFE trust bundles",
        "Apache-2.0",
        "third-party notice",
    ):
        assert term in report
