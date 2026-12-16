from __future__ import annotations

import copy
import json
from pathlib import Path

from truepanel.aegis.policy_root_quorum import STATUS_HOLD as PYTHON_HOLD
from truepanel.aegis.policy_root_quorum_consensus import (
    STATUS_HOLD,
    STATUS_REHEARSED,
    evaluate_policy_root_quorum_consensus,
)
from truepanel.holodeck.aegis_policy_root_quorum_consensus import (
    _receipts,
    run_policy_root_quorum_consensus_checkride,
)

ROOT = Path(__file__).resolve().parents[1]
CHECKRIDE = ROOT / "docs/evidence/aegis-policy-root-quorum-consensus-checkride-v1.json"


def test_two_implementations_must_agree_on_exact_quorum():
    python_receipt, go_receipt = _receipts()
    result = evaluate_policy_root_quorum_consensus(python_receipt, go_receipt)
    assert result["status"] == STATUS_REHEARSED
    assert result["implementation_diverse"] is True
    assert result["oracles"] == [
        "python-openssl-policy-root-quorum",
        "go-stdlib-policy-root-quorum",
    ]
    assert result["threshold"] == result["valid_unique_signers"] == 3
    assert result["separately_operated_custodians"] == 0


def test_held_or_divergent_oracle_fails_closed():
    python_receipt, go_receipt = _receipts()
    python_receipt["status"] = PYTHON_HOLD
    go_receipt["root_v2_sha256"] = "0" * 64
    go_receipt["threshold"] = 2
    result = evaluate_policy_root_quorum_consensus(python_receipt, go_receipt)
    assert result["status"] == STATUS_HOLD
    assert {
        "PythonQuorumHeld",
        "Root_V2ConsensusFailure",
        "ThresholdConsensusFailure",
    } <= set(result["errors"])


def test_identity_coverage_and_authority_are_fail_closed():
    python_receipt, go_receipt = _receipts()
    changed = copy.deepcopy(go_receipt)
    changed.update(
        {
            "oracle": "python-openssl-policy-root-quorum",
            "negative_scenarios": 0,
            "signature_verifications": 2,
            "runtime_dependency": True,
            "deployment_authority": True,
        }
    )
    result = evaluate_policy_root_quorum_consensus(python_receipt, changed)
    assert result["status"] == STATUS_HOLD
    assert {
        "GoOracleIdentityInvalid",
        "NegativeCoverageIncomplete",
        "SignatureCoverageIncomplete",
        "RuntimeDependencyEscalation",
        "AuthorityEscalation",
    } <= set(result["errors"])


def test_checkride_is_deterministic_correlated_and_preserves_cooling_proof():
    result = run_policy_root_quorum_consensus_checkride()
    assert result == json.loads(CHECKRIDE.read_bytes())
    measurements = result["measurements"]
    assert measurements["scenario_count"] == 16
    assert measurements["pass_count"] == 1
    assert measurements["hold_count"] == 15
    assert measurements["coverage_total"] == measurements["coverage_trusted"] == 176
    assert measurements["independent_implementations"] == 2
    assert measurements["separately_operated_custodians"] == 0
    assert measurements["independent_alert_reduction_percent"] == 90
    assert measurements["lead_samples"] == 27
    assert measurements["unsafe_recoveries"] == 0


def test_go_ci_mobile_hangar_and_prior_art_contracts():
    workflow = (ROOT / ".github/workflows/ci.yml").read_text() + (
        ROOT / ".github/workflows/aegis-attested-quorum-builder.yml"
    ).read_text()
    ui = (ROOT / "truepanel/web/static/reliability-view.js").read_text()
    report = (ROOT / "docs/AEGIS_POLICY_ROOT_QUORUM_CONSENSUS.md").read_text()
    registry = (ROOT / "truepanel/hangar/registry.json").read_text()
    go_oracle = ROOT / "development/interop/go-policy-root-quorum-oracle/main.go"
    go_test = ROOT / "development/interop/go-policy-root-quorum-oracle/main_test.go"
    assert go_oracle.is_file() and go_test.is_file()
    assert "policy-root-quorum-consensus:" in workflow
    assert "go test ./..." in workflow
    assert "Policy Root Quorum Consensus" in ui and "176 / 176 COVERED" in ui
    assert "@media(max-width:760px)" in ui
    assert "TP-EXP-0087" in registry
    for term in (
        "go-tuf",
        "TUF",
        "Sigstore",
        "SLSA",
        "Uptane",
        "Apache-2.0",
        "no third-party",
    ):
        assert term in report
