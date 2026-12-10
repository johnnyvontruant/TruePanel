from __future__ import annotations

import copy
import json
from pathlib import Path

from truepanel.aegis.policy_witness_consensus import (
    STATUS_HOLD,
    STATUS_REHEARSED,
    evaluate_policy_witness_consensus,
)
from truepanel.holodeck.aegis_policy_witness_consensus import (
    _receipts,
    run_policy_witness_consensus_checkride,
)

ROOT = Path(__file__).resolve().parents[1]
SUBJECT = ROOT / "docs/evidence/aegis-staging-commissioning-dossier-checkride-v1.json"
CHECKRIDE = ROOT / "docs/evidence/aegis-policy-witness-consensus-checkride-v1.json"


def test_two_policy_implementations_require_exact_safe_consensus():
    python, go = _receipts(SUBJECT.read_bytes())
    receipt = evaluate_policy_witness_consensus(python, go, SUBJECT.read_bytes())
    assert receipt["status"] == STATUS_REHEARSED
    assert receipt["implementation_diverse"] is True
    assert receipt["oracles"] == [
        "python-openssl-policy-witness",
        "go-stdlib-policy-witness",
    ]

    changed = copy.deepcopy(go)
    changed["policy_sha256"] = "0" * 64
    held = evaluate_policy_witness_consensus(python, changed, SUBJECT.read_bytes())
    assert held["status"] == STATUS_HOLD
    assert "PolicyConsensusFailure" in held["errors"]


def test_policy_oracle_disagreement_authority_and_unsafe_paths_hold():
    python, go = _receipts(SUBJECT.read_bytes())
    for field, value, error in (
        ("unsafe_acceptances", 1, "UnsafeAcceptance"),
        ("deployment_authority", True, "AuthorityEscalation"),
        ("network_calls", 1, "VerificationNetworkCall"),
        ("negative_scenarios", 0, "NegativeCoverageIncomplete"),
    ):
        changed = copy.deepcopy(go)
        changed[field] = value
        receipt = evaluate_policy_witness_consensus(
            python, changed, SUBJECT.read_bytes()
        )
        assert receipt["status"] == STATUS_HOLD
        assert error in receipt["errors"]


def test_checkride_is_deterministic_correlated_and_preserves_cooling_proof():
    result = run_policy_witness_consensus_checkride(SUBJECT)
    assert result == json.loads(CHECKRIDE.read_bytes())
    measurements = result["measurements"]
    assert measurements["scenario_count"] == 12
    assert measurements["pass_count"] == 1
    assert measurements["hold_count"] == 11
    assert measurements["coverage_total"] == measurements["coverage_trusted"] == 134
    assert measurements["independent_policy_implementations"] == 2
    assert measurements["separately_operated_witnesses"] == 0
    assert measurements["independent_alert_reduction_percent"] == 86
    assert measurements["lead_samples"] == 27
    assert measurements["unsafe_recoveries"] == 0


def test_go_oracle_is_stdlib_only_offline_and_replaceable():
    source = (
        ROOT / "development/interop/go-policy-witness-oracle/main.go"
    ).read_text()
    module = (ROOT / "development/interop/go-policy-witness-oracle/go.mod").read_text()
    assert '"crypto/ed25519"' in source
    assert '"crypto/x509"' in source
    assert '"encoding/json"' in source
    assert "ed25519.Verify" in source
    assert "unsafe oracle acceptance" in source
    assert "net/http" not in source
    assert "require" not in module


def test_ci_ui_hangar_and_prior_art_contracts():
    workflow = (ROOT / ".github/workflows/ci.yml").read_text()
    ui = (ROOT / "truepanel/web/static/reliability-view.js").read_text()
    report = (ROOT / "docs/AEGIS_POLICY_WITNESS_DIVERSITY.md").read_text()
    registry = (ROOT / "truepanel/hangar/registry.json").read_text()
    assert "policy-witness-diversity:" in workflow
    assert "go-policy-witness-oracle" in workflow
    assert "Policy Witness Diversity" in ui
    assert "134 / 134 COVERED" in ui
    assert "TP-EXP-0084" in registry
    for term in (
        "Witness v0.12.0",
        "TUF",
        "OPA v1.23.1",
        "Cedar",
        "Apache-2.0",
    ):
        assert term in report
