from __future__ import annotations

import json
from pathlib import Path

from truepanel.aegis.independent_policy_witness import (
    REQUIRED_ORACLES,
    STATUS_HOLD,
    STATUS_REHEARSED,
    verify_policy_bundle,
)
from truepanel.holodeck.aegis_independent_policy_witness import (
    _external_receipt,
    export_signed_policy_witness_bundle,
    run_independent_policy_witness_checkride,
)

ROOT = Path(__file__).resolve().parents[1]
SUBJECT = ROOT / "docs/evidence/aegis-staging-commissioning-dossier-checkride-v1.json"
CHECKRIDE = ROOT / "docs/evidence/aegis-independent-policy-witness-checkride-v1.json"


def test_real_signed_policy_and_two_distinct_witnesses_pass(tmp_path):
    external_path = tmp_path / "external.json"
    external_path.write_text(json.dumps(_external_receipt(SUBJECT.read_bytes())))
    bundle = tmp_path / "bundle"
    receipt = export_signed_policy_witness_bundle(external_path, SUBJECT, bundle)
    assert receipt["status"] == STATUS_REHEARSED
    assert receipt["witnesses"] == ["witness-alpha", "witness-bravo"]
    assert not list(bundle.glob("*-private.pem"))
    assert len(list(bundle.glob("*-public.pem"))) == 3


def test_corrupt_witness_signature_holds(tmp_path):
    external_path = tmp_path / "external.json"
    external = _external_receipt(SUBJECT.read_bytes())
    external_path.write_text(json.dumps(external))
    bundle = tmp_path / "bundle"
    export_signed_policy_witness_bundle(external_path, SUBJECT, bundle)
    policy = json.loads((bundle / "policy.json").read_bytes())
    decisions = [
        json.loads((bundle / f"{identity}-decision.json").read_bytes())
        for identity in ("witness-alpha", "witness-bravo")
    ]
    decisions[1]["signature"] = "YmFk"
    receipt = verify_policy_bundle(
        subject=SUBJECT.read_bytes(),
        external_receipt=external,
        policy=policy,
        policy_signature=(bundle / "policy.sig").read_bytes(),
        policy_public_key=bundle / "policy-root-public.pem",
        decisions=decisions,
        witness_public_keys={
            identity: bundle / f"{identity}-public.pem"
            for identity in ("witness-alpha", "witness-bravo")
        },
        directory=bundle,
    )
    assert receipt["status"] == STATUS_HOLD
    assert "WitnessSignatureInvalid" in receipt["errors"]


def test_checkride_is_deterministic_correlated_and_preserves_cooling_proof():
    result = run_independent_policy_witness_checkride(SUBJECT)
    assert result == json.loads(CHECKRIDE.read_bytes())
    measurements = result["measurements"]
    assert measurements["scenario_count"] == 12
    assert measurements["pass_count"] == 1
    assert measurements["hold_count"] == 11
    assert measurements["coverage_total"] == measurements["coverage_trusted"] == 122
    assert measurements["independent_witness_keys"] == 2
    assert measurements["independent_alert_reduction_percent"] == 83
    assert measurements["lead_samples"] == 27
    assert measurements["unsafe_recoveries"] == 0


def test_policy_witness_ci_ui_and_prior_art_contracts():
    workflow = (ROOT / ".github/workflows/ci.yml").read_text()
    ui = (ROOT / "truepanel/web/static/reliability-view.js").read_text()
    report = (ROOT / "docs/AEGIS_INDEPENDENT_POLICY_WITNESS.md").read_text()
    registry = (ROOT / "truepanel/hangar/registry.json").read_text()
    assert "independent-policy-witness:" in workflow
    assert "policy-root-private.pem" in workflow
    assert "Independent Policy Witness" in ui and "122 / 122 COVERED" in ui
    assert "TP-EXP-0083" in registry
    for term in (
        "Witness v0.12.0",
        "OPA v1.23.0",
        "policy-controller",
        "Apache-2.0",
    ):
        assert term in report
    assert list(REQUIRED_ORACLES) == [
        "python-openssl-dsse",
        "go-stdlib-dsse",
        "go-securesystemslib-dsse",
    ]
