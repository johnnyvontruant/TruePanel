from __future__ import annotations

import copy
import json
from pathlib import Path

from truepanel.aegis.cross_runner_quorum_consensus import (
    STATUS_HOLD,
    STATUS_REHEARSED,
    evaluate_cross_runner_quorum_consensus,
)
from truepanel.aegis.quorum_runner_receipt import bundle_digest
from truepanel.holodeck.aegis_cross_runner_quorum_consensus import (
    _runner_receipts,
    run_cross_runner_quorum_consensus_checkride,
)

ROOT = Path(__file__).resolve().parents[1]
CHECKRIDE = ROOT / "docs/evidence/aegis-cross-runner-quorum-consensus-checkride-v1.json"


def test_linux_and_macos_runner_receipts_must_agree():
    python, go, python_runner, go_runner = _runner_receipts()
    result = evaluate_cross_runner_quorum_consensus(
        python, go, python_runner, go_runner
    )
    assert result["status"] == STATUS_REHEARSED
    assert result["distinct_runner_jobs"] == 2
    assert result["distinct_runner_operating_systems"] == 2
    assert result["separately_operated_verifier_organizations"] == 0
    assert result["artifact_attestations"] == 0


def test_digest_run_source_and_bundle_divergence_hold():
    python, go, python_runner, go_runner = _runner_receipts()
    changed = copy.deepcopy(go_runner)
    changed.update(
        {
            "verifier_receipt_sha256": "0" * 64,
            "workflow_run_id": 999,
            "source_sha": "3" * 40,
            "public_bundle_sha256": "4" * 64,
        }
    )
    result = evaluate_cross_runner_quorum_consensus(python, go, python_runner, changed)
    assert result["status"] == STATUS_HOLD
    assert {
        "GoReceiptDigestMismatch",
        "WorkflowRunMismatch",
        "SourceRevisionMismatch",
        "PublicBundleMismatch",
    } <= set(result["errors"])


def test_runner_identity_isolation_and_authority_hold():
    python, go, python_runner, go_runner = _runner_receipts()
    changed = copy.deepcopy(go_runner)
    changed.update(
        {
            "runner_job": python_runner["runner_job"],
            "runner_os": python_runner["runner_os"],
            "github_hosted": False,
            "fresh_runner_claimed": False,
            "separately_operated": True,
            "secrets_consumed": True,
            "deployment_authority": True,
        }
    )
    result = evaluate_cross_runner_quorum_consensus(python, go, python_runner, changed)
    assert result["status"] == STATUS_HOLD
    assert {
        "RunnerJobNotDistinct",
        "RunnerOSNotDistinct",
        "GoHostedRunnerUnproven",
        "GoFreshRunnerUnproven",
        "GoOperatorClaimUnsupported",
        "GoSecretConsumptionDetected",
        "GoAuthorityEscalation",
    } <= set(result["errors"])


def test_bundle_digest_binds_names_and_bytes(tmp_path: Path):
    bundle = tmp_path / "bundle"
    bundle.mkdir()
    (bundle / "a.json").write_text("{}\n")
    first = bundle_digest(bundle)
    (bundle / "a.json").write_text('{"changed":true}\n')
    assert bundle_digest(bundle) != first
    (bundle / "a.json").rename(bundle / "b.json")
    assert bundle_digest(bundle) != first


def test_checkride_is_deterministic_correlated_and_preserves_cooling_proof():
    result = run_cross_runner_quorum_consensus_checkride()
    assert result == json.loads(CHECKRIDE.read_bytes())
    measurements = result["measurements"]
    assert measurements["scenario_count"] == 20
    assert measurements["pass_count"] == 1
    assert measurements["hold_count"] == 19
    assert measurements["coverage_total"] == measurements["coverage_trusted"] == 196
    assert measurements["distinct_runner_jobs"] == 2
    assert measurements["distinct_runner_operating_systems"] == 2
    assert measurements["separately_operated_verifier_organizations"] == 0
    assert measurements["independent_alert_reduction_percent"] == 91
    assert measurements["lead_samples"] == 27
    assert measurements["unsafe_recoveries"] == 0


def test_ci_mobile_hangar_and_prior_art_contracts():
    workflow = (ROOT / ".github/workflows/ci.yml").read_text() + (
        ROOT / ".github/workflows/aegis-attested-quorum-builder.yml"
    ).read_text()
    ui = (ROOT / "truepanel/web/static/reliability-view.js").read_text()
    report = (ROOT / "docs/AEGIS_CROSS_RUNNER_QUORUM_CONSENSUS.md").read_text()
    registry = (ROOT / "truepanel/hangar/registry.json").read_text()
    for job in (
        "policy-root-quorum-python-runner:",
        "policy-root-quorum-go-runner:",
        "policy-root-quorum-consensus:",
        "runs-on: macos-15",
    ):
        assert job in workflow
    assert "Cross-Runner Quorum Consensus" in ui and "196 / 196 COVERED" in ui
    assert "@media(max-width:760px)" in ui
    assert "TP-EXP-0088" in registry
    for term in (
        "GitHub Actions",
        "SLSA",
        "in-toto",
        "Sigstore",
        "Apache-2.0",
        "no third-party",
    ):
        assert term in report
