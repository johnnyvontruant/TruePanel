from __future__ import annotations

import copy
import json
from pathlib import Path

from truepanel.aegis.runner_attestation_consensus import (
    STATUS_HOLD,
    evaluate_attested_runner_consensus,
)
from truepanel.holodeck.aegis_attested_runner_consensus import _evidence
from truepanel.holodeck.aegis_initiating_workflow_provenance import (
    run_initiating_workflow_provenance_checkride,
)

ROOT = Path(__file__).resolve().parents[1]
CHECKRIDE = ROOT / "docs/evidence/aegis-initiating-workflow-provenance-checkride-v1.json"


def test_initiating_workflow_run_and_attempt_are_certificate_bound():
    result = evaluate_attested_runner_consensus(*_evidence())
    assert result["cryptographic_invocation_identity"] is True
    assert result["certificate_build_config_uri"].endswith(
        "/.github/workflows/ci.yml@refs/heads/main"
    )
    assert result["certificate_build_config_digest"] == result["source_sha"]
    assert result["certificate_run_invocation_uri"].endswith("/attempts/1")


def test_initiating_workflow_and_run_substitution_fail_closed():
    values = list(_evidence())
    changed = copy.deepcopy(values[4])
    changed["certificate_build_config_uri"] = (
        "https://github.com/other/repo/.github/workflows/ci.yml@refs/heads/main"
    )
    changed["certificate_run_invocation_uri"] = (
        "https://github.com/johnnyvontruant/TruePanel/actions/runs/999/attempts/1"
    )
    values[4] = changed
    result = evaluate_attested_runner_consensus(*values)
    assert result["status"] == STATUS_HOLD
    assert {
        "GoCertificateInitiatingWorkflowMismatch",
        "GoCertificateRunInvocationMismatch",
    } <= set(result["errors"])


def test_checkride_is_deterministic_correlated_and_preserves_cooling_proof():
    result = run_initiating_workflow_provenance_checkride()
    assert result == json.loads(CHECKRIDE.read_bytes())
    measurements = result["measurements"]
    assert measurements["scenario_count"] == 7
    assert measurements["coverage_total"] == measurements["coverage_trusted"] == 241
    assert measurements["independent_alert_reduction_percent"] == 94
    assert measurements["lead_samples"] == 27
    assert measurements["unsafe_recoveries"] == 0


def test_ci_mobile_hangar_and_prior_art_contracts():
    builder = (
        ROOT / ".github/workflows/aegis-attested-quorum-builder.yml"
    ).read_text()
    ui = (ROOT / "truepanel/web/static/reliability-view.js").read_text()
    report = (ROOT / "docs/AEGIS_INITIATING_WORKFLOW_PROVENANCE.md").read_text()
    registry = (ROOT / "truepanel/hangar/registry.json").read_text()
    for term in (
        '--workflow-trigger "$GITHUB_EVENT_NAME"',
        "aegis-initiating-workflow-provenance-checkride-v1.json",
    ):
        assert term in builder
    assert "Initiating Workflow Provenance" in ui and "241 / 241 COVERED" in ui
    assert "TP-EXP-0092" in registry
    for term in (
        "buildConfigURI",
        "buildConfigDigest",
        "runInvocationURI",
        "Fulcio",
        "SLSA",
        "MIT",
        "Apache-2.0",
        "rejected",
    ):
        assert term in report
