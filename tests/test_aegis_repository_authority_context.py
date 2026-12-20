from __future__ import annotations

import copy
import json
from pathlib import Path

import pytest

from truepanel.aegis.runner_attestation_consensus import (
    REPOSITORY_OWNER_ID,
    REPOSITORY_OWNER_URI,
    REPOSITORY_VISIBILITY,
    STATUS_HOLD,
    build_verification_receipt,
    evaluate_attested_runner_consensus,
)
from truepanel.holodeck.aegis_attested_runner_consensus import _evidence
from truepanel.holodeck.aegis_repository_authority_context import (
    run_repository_authority_context_checkride,
)

ROOT = Path(__file__).resolve().parents[1]
CHECKRIDE = ROOT / "docs/evidence/aegis-repository-authority-context-v1.json"


def test_repository_owner_and_visibility_are_certificate_bound():
    result = evaluate_attested_runner_consensus(*_evidence())
    assert result["cryptographic_repository_authority_context"] is True
    assert result["certificate_source_repository_owner_uri"] == REPOSITORY_OWNER_URI
    assert (
        result["certificate_source_repository_owner_identifier"]
        == REPOSITORY_OWNER_ID
    )
    assert (
        result["certificate_source_repository_visibility_at_signing"]
        == REPOSITORY_VISIBILITY
    )


def test_owner_identity_and_visibility_substitution_fail_closed():
    values = list(_evidence())
    changed = copy.deepcopy(values[4])
    changed["certificate_source_repository_owner_identifier"] = "999"
    changed["certificate_source_repository_visibility_at_signing"] = "private"
    values[4] = changed
    result = evaluate_attested_runner_consensus(*values)
    assert result["status"] == STATUS_HOLD
    assert {
        "GoCertificateRepositoryOwnerIdentityMismatch",
        "GoCertificateRepositoryVisibilityMismatch",
    } <= set(result["errors"])


def test_normalizer_requires_signed_owner_and_visibility(tmp_path: Path):
    subject = tmp_path / "receipt.json"
    bundle = tmp_path / "bundle.json"
    subject.write_text("{}\n")
    bundle.write_text("{}\n")
    source_sha = "a" * 40
    certificate = {
        "issuer": "https://token.actions.githubusercontent.com",
        "subjectAlternativeName": (
            "https://github.com/johnnyvontruant/TruePanel/.github/workflows/"
            "aegis-attested-quorum-builder.yml@refs/heads/main"
        ),
        "buildSignerURI": (
            "https://github.com/johnnyvontruant/TruePanel/.github/workflows/"
            "aegis-attested-quorum-builder.yml@refs/heads/main"
        ),
        "buildSignerDigest": source_sha,
        "sourceRepositoryURI": "https://github.com/johnnyvontruant/TruePanel",
        "sourceRepositoryIdentifier": "1286437406",
        "sourceRepositoryOwnerURI": REPOSITORY_OWNER_URI,
        "sourceRepositoryOwnerIdentifier": REPOSITORY_OWNER_ID,
        "sourceRepositoryVisibilityAtSigning": "private",
        "sourceRepositoryDigest": source_sha,
        "sourceRepositoryRef": "refs/heads/main",
        "buildConfigURI": (
            "https://github.com/johnnyvontruant/TruePanel/.github/workflows/"
            "ci.yml@refs/heads/main"
        ),
        "buildConfigDigest": source_sha,
        "buildTrigger": "push",
        "runInvocationURI": (
            "https://github.com/johnnyvontruant/TruePanel/actions/runs/1/attempts/1"
        ),
        "runnerEnvironment": "github-hosted",
    }
    result = [{
        "verificationResult": {
            "statement": {
                "predicateType": "https://slsa.dev/provenance/v1",
                "subject": [{"digest": {"sha256": "ca3d163bab055381827226140568f3bef7eaac187cebd76878e0b63e9e442356"}}],
            },
            "signature": {"certificate": certificate},
            "verifiedTimestamps": [{"type": "Tlog"}],
        }
    }]
    with pytest.raises(ValueError, match="repository visibility mismatch"):
        build_verification_receipt(
            result,
            subject=subject,
            bundle=bundle,
            fulcio_oracle={},
            runner_job="job",
            workflow_run_id=1,
            workflow_run_attempt=1,
            source_sha=source_sha,
            workflow_trigger="push",
        )


def test_checkride_is_deterministic_correlated_and_preserves_cooling_proof():
    result = run_repository_authority_context_checkride()
    assert result == json.loads(CHECKRIDE.read_bytes())
    measurements = result["measurements"]
    assert measurements["coverage_total"] == measurements["coverage_trusted"] == 247
    assert measurements["independent_alert_reduction_percent"] == 95
    assert measurements["lead_samples"] == 27
    assert measurements["verified_deployment_environment_claims"] == 0
    assert measurements["unsafe_recoveries"] == 0


def test_ci_mobile_hangar_and_prior_art_contracts():
    builder = (
        ROOT / ".github/workflows/aegis-attested-quorum-builder.yml"
    ).read_text()
    ui = (ROOT / "truepanel/web/static/reliability-view.js").read_text()
    report = (ROOT / "docs/AEGIS_REPOSITORY_AUTHORITY_CONTEXT.md").read_text()
    registry = (ROOT / "truepanel/hangar/registry.json").read_text()
    assert "aegis-repository-authority-context-v1.json" in builder
    assert "Repository Authority Context" in ui and "247 / 247 COVERED" in ui
    assert "TP-EXP-0093" in registry
    for term in (
        "sourceRepositoryOwnerIdentifier",
        "sourceRepositoryVisibilityAtSigning",
        "deploymentEnvironment",
        "Fulcio",
        "sigstore-go",
        "Apache-2.0",
        "rejected",
    ):
        assert term in report
