from __future__ import annotations

import hashlib
import json
from pathlib import Path

from truepanel.aegis.external_dsse_conformance import (
    EXTERNAL_DEPENDENCY,
    EXTERNAL_ORACLE,
    EXTERNAL_VERSION,
    STATUS_HOLD,
    STATUS_REHEARSED,
    evaluate_external_conformance,
)
from truepanel.aegis.portable_evidence_consensus import STATUS_CONSENSUS
from truepanel.holodeck.aegis_external_dsse_conformance import (
    run_external_dsse_conformance_checkride,
)

ROOT = Path(__file__).resolve().parents[1]
SUBJECT = ROOT / "docs/evidence/aegis-staging-commissioning-dossier-checkride-v1.json"
CHECKRIDE = ROOT / "docs/evidence/aegis-external-dsse-conformance-checkride-v1.json"


def _receipts():
    digest = hashlib.sha256(SUBJECT.read_bytes()).hexdigest()
    common = {
        "status": STATUS_CONSENSUS,
        "subject_sha256": digest,
        "unsafe_acceptances": 0,
        "production_trusted": False,
        "deployment_authority": False,
        "runtime_dependency": False,
        "network_calls": 0,
    }
    python = {**common, "oracle": "python-openssl-dsse"}
    go = {**common, "oracle": "go-stdlib-dsse"}
    external = {
        **common,
        "oracle": EXTERNAL_ORACLE,
        "dependency": EXTERNAL_DEPENDENCY,
        "dependency_version": EXTERNAL_VERSION,
        "dependency_license": "MIT",
        "signature_verified": True,
        "positive_scenarios": 1,
        "negative_scenarios": 7,
    }
    return python, go, external


def test_external_oracle_consensus_requires_pinned_licensed_safe_dependency():
    python, go, external = _receipts()
    receipt = evaluate_external_conformance(
        python, go, external, SUBJECT.read_bytes()
    )
    assert receipt["status"] == STATUS_REHEARSED
    assert receipt["external_dependency"].endswith("@v0.11.1")
    external["dependency_version"] = "main"
    assert (
        evaluate_external_conformance(python, go, external, SUBJECT.read_bytes())[
            "status"
        ]
        == STATUS_HOLD
    )


def test_external_oracle_disagreement_and_authority_escalation_hold():
    python, go, external = _receipts()
    external["production_trusted"] = True
    receipt = evaluate_external_conformance(
        python, go, external, SUBJECT.read_bytes()
    )
    assert receipt["status"] == STATUS_HOLD
    assert "AuthorityEscalation" in receipt["errors"]


def test_holodeck_corpus_is_deterministic_correlated_and_preserves_cooling_proof():
    result = run_external_dsse_conformance_checkride(SUBJECT)
    assert result == json.loads(CHECKRIDE.read_bytes())
    measurements = result["measurements"]
    assert measurements["scenario_count"] == 10
    assert measurements["pass_count"] == 1
    assert measurements["hold_count"] == 9
    assert measurements["coverage_total"] == measurements["coverage_trusted"] == 110
    assert measurements["independent_policy_oracles"] == 3
    assert measurements["independent_alert_reduction_percent"] == 80
    assert measurements["lead_samples"] == 27
    assert measurements["unsafe_recoveries"] == 0


def test_external_oracle_ci_ui_and_provenance_contracts():
    source = (
        ROOT / "development/interop/go-securesystemslib-oracle/main.go"
    ).read_text()
    module = (
        ROOT / "development/interop/go-securesystemslib-oracle/go.mod"
    ).read_text()
    sums = (
        ROOT / "development/interop/go-securesystemslib-oracle/go.sum"
    ).read_text()
    notice = (
        ROOT / "development/interop/go-securesystemslib-oracle/THIRD_PARTY_NOTICES.md"
    ).read_text()
    workflow = (ROOT / ".github/workflows/ci.yml").read_text()
    ui = (ROOT / "truepanel/web/static/reliability-view.js").read_text()
    report = (ROOT / "docs/AEGIS_EXTERNAL_DSSE_CONFORMANCE.md").read_text()
    assert "dsse.NewEnvelopeVerifier" in source
    assert "go-securesystemslib v0.11.1" in module
    assert "go-securesystemslib v0.11.1 h1:" in sums
    assert "MIT" in notice and "NYU Secure Systems Lab" in notice
    assert "external-dsse-conformance:" in workflow
    assert "go mod download" in workflow and "go mod verify" in workflow
    assert "External DSSE Conformance" in ui and "110 / 110 COVERED" in ui
    for term in ("Witness", "sigstore-go", "slsa-verifier", "v0.11.1"):
        assert term in report
