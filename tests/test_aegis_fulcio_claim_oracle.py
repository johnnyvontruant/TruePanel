from __future__ import annotations

import copy
import hashlib
import json
from pathlib import Path

import pytest

from truepanel.aegis.fulcio_claim_policy import appraise_fulcio_claim_oracle
from truepanel.aegis.runner_attestation_consensus import (
    REPOSITORY,
    STATUS_HOLD,
    evaluate_attested_runner_consensus,
)
from truepanel.holodeck.aegis_attested_runner_consensus import _evidence
from truepanel.holodeck.aegis_fulcio_claim_oracle import (
    run_fulcio_claim_oracle_checkride,
)

ROOT = Path(__file__).resolve().parents[1]
CHECKRIDE = ROOT / "docs/evidence/aegis-fulcio-claim-oracle-v1.json"


def _certificate() -> dict[str, str]:
    return {
        "issuer": "https://token.actions.githubusercontent.com",
        "buildSignerURI": "https://github.com/johnnyvontruant/TruePanel/.github/workflows/aegis-attested-quorum-builder.yml@refs/heads/main",
        "buildSignerDigest": "a" * 40,
        "runnerEnvironment": "github-hosted",
        "sourceRepositoryURI": "https://github.com/johnnyvontruant/TruePanel",
        "sourceRepositoryDigest": "a" * 40,
        "sourceRepositoryRef": "refs/heads/main",
        "sourceRepositoryIdentifier": "1286437406",
        "sourceRepositoryOwnerURI": "https://github.com/johnnyvontruant",
        "sourceRepositoryOwnerIdentifier": "50461284",
        "buildConfigURI": "https://github.com/johnnyvontruant/TruePanel/.github/workflows/ci.yml@refs/heads/main",
        "buildConfigDigest": "a" * 40,
        "buildTrigger": "pull_request",
        "runInvocationURI": "https://github.com/johnnyvontruant/TruePanel/actions/runs/1/attempts/1",
        "sourceRepositoryVisibilityAtSigning": "public",
    }


def _oracle(bundle: Path, certificate: dict[str, str]) -> dict[str, object]:
    fields = {
        "issuer": "issuer",
        "build_signer_uri": "buildSignerURI",
        "build_signer_digest": "buildSignerDigest",
        "runner_environment": "runnerEnvironment",
        "source_repository_uri": "sourceRepositoryURI",
        "source_repository_digest": "sourceRepositoryDigest",
        "source_repository_ref": "sourceRepositoryRef",
        "source_repository_identifier": "sourceRepositoryIdentifier",
        "source_repository_owner_uri": "sourceRepositoryOwnerURI",
        "source_repository_owner_identifier": "sourceRepositoryOwnerIdentifier",
        "build_config_uri": "buildConfigURI",
        "build_config_digest": "buildConfigDigest",
        "build_trigger": "buildTrigger",
        "run_invocation_uri": "runInvocationURI",
        "source_repository_visibility_at_signing": (
            "sourceRepositoryVisibilityAtSigning"
        ),
    }
    result: dict[str, object] = {
        "schema": "truepanel.fulcio-certificate-oracle/v1",
        "status": "FULCIO_CERTIFICATE_CLAIMS_PARSED",
        "oracle": "go-fulcio-certificate",
        "wrapper": "truepanel-owned",
        "dependency": "github.com/sigstore/fulcio/pkg/certificate",
        "dependency_version": "v1.10.2",
        "dependency_license": "Apache-2.0",
        "bundle_sha256": hashlib.sha256(bundle.read_bytes()).hexdigest(),
        "certificate_sha256": "c" * 64,
        "deployment_environment": "",
        "token_subject": f"repo:{REPOSITORY}:pull_request",
        "network_calls": 0,
        "signature_verified": False,
        "runtime_dependency": False,
        "production_trusted": False,
        "deployment_authority": False,
    }
    result.update({target: certificate[source] for target, source in fields.items()})
    return result


def test_oracle_is_bound_to_verified_bundle_and_overlapping_claims(tmp_path: Path):
    bundle = tmp_path / "bundle.json"
    bundle.write_text("{}\n")
    certificate = _certificate()
    result = appraise_fulcio_claim_oracle(
        _oracle(bundle, certificate),
        bundle=bundle,
        certificate=certificate,
        repository=REPOSITORY,
        workflow_trigger="pull_request",
    )
    assert result["token_subject"] == f"repo:{REPOSITORY}:pull_request"
    assert result["deployment_environment"] == ""
    assert result["cryptographic_token_subject"] is True
    assert result["deployment_authority"] is False


@pytest.mark.parametrize(
    ("field", "value", "message"),
    [
        ("token_subject", "repo:other/project:pull_request", "token subject"),
        ("deployment_environment", "production", "not authorized"),
        ("bundle_sha256", "0" * 64, "bundle mismatch"),
        ("dependency_version", "latest", "version mismatch"),
        ("signature_verified", True, "overstated signature"),
        ("deployment_authority", True, "escalated authority"),
    ],
)
def test_oracle_policy_fails_closed(
    tmp_path: Path, field: str, value: object, message: str
):
    bundle = tmp_path / "bundle.json"
    bundle.write_text("{}\n")
    certificate = _certificate()
    oracle = _oracle(bundle, certificate)
    oracle[field] = value
    with pytest.raises(ValueError, match=message):
        appraise_fulcio_claim_oracle(
            oracle,
            bundle=bundle,
            certificate=certificate,
            repository=REPOSITORY,
            workflow_trigger="pull_request",
        )


def test_overlapping_verified_claim_disagreement_fails_closed(tmp_path: Path):
    bundle = tmp_path / "bundle.json"
    bundle.write_text("{}\n")
    certificate = _certificate()
    oracle = _oracle(bundle, certificate)
    oracle["source_repository_owner_identifier"] = "999"
    with pytest.raises(ValueError, match="claim disagreement"):
        appraise_fulcio_claim_oracle(
            oracle,
            bundle=bundle,
            certificate=certificate,
            repository=REPOSITORY,
            workflow_trigger="pull_request",
        )


def test_consensus_rejects_token_subject_and_environment_substitution():
    values = list(_evidence())
    changed = copy.deepcopy(values[4])
    changed["certificate_token_subject"] = "repo:other/project:pull_request"
    changed["certificate_deployment_environment"] = "production"
    values[4] = changed
    result = evaluate_attested_runner_consensus(*values)
    assert result["status"] == STATUS_HOLD
    assert {
        "GoCertificateTokenSubjectMismatch",
        "GoCertificateDeploymentEnvironmentUnexpected",
        "TokenSubjectConsensusMismatch",
        "DeploymentEnvironmentConsensusMismatch",
    } <= set(result["errors"])


def test_checkride_is_deterministic_correlated_and_preserves_cooling_proof():
    result = run_fulcio_claim_oracle_checkride()
    assert result == json.loads(CHECKRIDE.read_bytes())
    measurements = result["measurements"]
    assert measurements["coverage_total"] == measurements["coverage_trusted"] == 254
    assert measurements["verified_token_subject_claims"] == 2
    assert measurements["verified_deployment_environment_claims"] == 0
    assert measurements["independent_alert_reduction_percent"] == 96
    assert measurements["lead_samples"] == 27
    assert measurements["unsafe_recoveries"] == 0


def test_ci_mobile_hangar_and_prior_art_contracts():
    builder = (
        ROOT / ".github/workflows/aegis-attested-quorum-builder.yml"
    ).read_text()
    ui = (ROOT / "truepanel/web/static/reliability-view.js").read_text()
    report = (ROOT / "docs/AEGIS_FULCIO_CLAIM_ORACLE.md").read_text()
    registry = (ROOT / "truepanel/hangar/registry.json").read_text()
    for term in (
        "go-fulcio-certificate-oracle",
        "--fulcio-oracle",
        "aegis-fulcio-claim-oracle-v1.json",
        "go mod verify",
    ):
        assert term in builder
    assert "Fulcio Claim Oracle" in ui and "254 / 254 COVERED" in ui
    assert "TP-EXP-0094" in registry
    for term in (
        "Fulcio",
        "OIDDeploymentEnvironment",
        "OIDTokenSubject",
        "v1.10.2",
        "Apache-2.0",
        "rejected",
    ):
        assert term in report
