from __future__ import annotations

import copy
import json
from pathlib import Path

from truepanel.aegis.reusable_builder_boundary import (
    BUILDER_WORKFLOW,
    STATUS_HOLD,
    STATUS_REHEARSED,
    evaluate_reusable_builder_boundary,
)
from truepanel.holodeck.aegis_reusable_builder_boundary import (
    _attested,
    run_reusable_builder_boundary_checkride,
)

ROOT = Path(__file__).resolve().parents[1]
CHECKRIDE = ROOT / "docs/evidence/aegis-cryptographic-workflow-claims-checkride-v1.json"


def _evaluate(**changes):
    attested = _attested()
    sha = attested["source_sha"]
    values = {
        "signer_workflow": BUILDER_WORKFLOW,
        "builder_workflow_sha": sha,
        "expected_workflow_sha": sha,
        "source_sha": sha,
        "same_repository": True,
        "immutable_reference": False,
        "protected_workflow": False,
        "separately_administered": False,
    }
    values.update(changes)
    return evaluate_reusable_builder_boundary(attested, **values)


def test_current_reusable_boundary_rehearses_without_claiming_trust():
    result = _evaluate()
    assert result["status"] == STATUS_REHEARSED
    assert result["reusable_workflow_identity_verified"] is True
    assert result["cryptographic_workflow_claims_verified"] is True
    assert result["trusted_builder_isolation"] is False
    assert result["trust_promotion_ready"] is False
    assert result["production_trusted"] is False
    assert set(result["coverage_gaps"]) == {
        "SameRepositoryCallerControl",
        "ImmutableWorkflowReferenceMissing",
        "ProtectedWorkflowUnverified",
        "IndependentAdministrationMissing",
    }


def test_workflow_digest_source_and_authority_fail_closed():
    attested = _attested()
    changed = copy.deepcopy(attested)
    changed["source_sha"] = "2" * 40
    result = evaluate_reusable_builder_boundary(
        changed,
        signer_workflow="other/workflow.yml",
        builder_workflow_sha="0" * 40,
        expected_workflow_sha="1" * 40,
        source_sha="3" * 40,
        same_repository=True,
        immutable_reference=False,
        protected_workflow=False,
        separately_administered=False,
        deployment_authority=True,
    )
    assert result["status"] == STATUS_HOLD
    assert {
        "SignerWorkflowMismatch",
        "BuilderWorkflowDigestMismatch",
        "SourceRevisionMismatch",
        "AuthorityEscalation",
    } <= set(result["errors"])


def test_only_external_immutable_protected_administration_models_isolation():
    isolated = _evaluate(
        same_repository=False,
        immutable_reference=True,
        protected_workflow=True,
        separately_administered=True,
    )
    same_repo = _evaluate(
        immutable_reference=True,
        protected_workflow=True,
        separately_administered=True,
    )
    assert isolated["trusted_builder_isolation"] is True
    assert same_repo["trusted_builder_isolation"] is False


def test_checkride_is_deterministic_and_preserves_cooling_proof():
    result = run_reusable_builder_boundary_checkride()
    assert result == json.loads(CHECKRIDE.read_bytes())
    measurements = result["measurements"]
    assert measurements["scenario_count"] == 10
    assert measurements["coverage_total"] == measurements["coverage_trusted"] == 234
    assert measurements["trusted_builder_isolation"] is False
    assert measurements["independent_alert_reduction_percent"] == 92
    assert measurements["lead_samples"] == 27
    assert measurements["unsafe_recoveries"] == 0


def test_ci_mobile_hangar_and_prior_art_contracts():
    caller = (ROOT / ".github/workflows/ci.yml").read_text()
    builder = (
        ROOT / ".github/workflows/aegis-attested-quorum-builder.yml"
    ).read_text()
    ui = (ROOT / "truepanel/web/static/reliability-view.js").read_text()
    report = (ROOT / "docs/AEGIS_CRYPTOGRAPHIC_WORKFLOW_CLAIMS.md").read_text()
    registry = (ROOT / "truepanel/hangar/registry.json").read_text()
    assert "uses: ./.github/workflows/aegis-attested-quorum-builder.yml" in caller
    assert "workflow_call:" in builder
    assert "id-token: write" in caller and "attestations: write" in caller
    assert "--signer-workflow" in builder and "aegis-attested-quorum-builder.yml" in builder
    assert '--signer-digest "$GITHUB_SHA"' in builder
    assert "Reusable Builder Boundary" in ui and "234 / 234 COVERED" in ui
    assert "@media(max-width:760px)" in ui
    assert "TP-EXP-0091" in registry
    for term in (
        "reusable workflow",
        "job_workflow_ref",
        "buildSignerDigest",
        "sourceRepositoryIdentifier",
        "GitHub CLI",
        "sigstore-go",
        "SLSA",
        "MIT",
        "Apache-2.0",
        "rejected",
    ):
        assert term in report
