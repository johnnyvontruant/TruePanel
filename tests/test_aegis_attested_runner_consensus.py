from __future__ import annotations

import copy
import hashlib
import json
from pathlib import Path

import pytest

from truepanel.aegis.runner_attestation_consensus import (
    STATUS_HOLD,
    STATUS_REHEARSED,
    build_verification_receipt,
    evaluate_attested_runner_consensus,
)
from truepanel.holodeck.aegis_attested_runner_consensus import (
    _evidence,
    run_attested_runner_consensus_checkride,
)

ROOT = Path(__file__).resolve().parents[1]
CHECKRIDE = ROOT / "docs/evidence/aegis-cryptographic-runner-attestation-checkride-v1.json"


def _oracle(certificate: dict[str, str], bundle: Path) -> dict[str, object]:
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
        "token_subject": (
            "repo:johnnyvontruant/TruePanel:ref:refs/heads/main"
        ),
        "network_calls": 0,
        "signature_verified": False,
        "runtime_dependency": False,
        "production_trusted": False,
        "deployment_authority": False,
    }
    result.update({target: certificate[source] for target, source in fields.items()})
    return result


def test_two_exact_attested_receipts_rehearse_without_inflating_independence():
    result = evaluate_attested_runner_consensus(*_evidence())
    assert result["status"] == STATUS_REHEARSED
    assert result["artifact_attestations"] == 2
    assert result["verified_transparency_timestamps"] == 2
    assert result["separately_operated_verifier_organizations"] == 0
    assert result["cryptographically_distinct_job_identities"] == 0
    assert result["trusted_builder_isolation"] is False
    assert result["production_trusted"] is False


def test_subject_identity_transparency_and_authority_fail_closed():
    values = list(_evidence())
    changed = copy.deepcopy(values[4])
    changed.update(
        {
            "subject_sha256": "0" * 64,
            "repository_id": "999",
            "verified_transparency_timestamps": 0,
            "separately_operated": True,
            "deployment_authority": True,
        }
    )
    values[4] = changed
    result = evaluate_attested_runner_consensus(*values)
    assert result["status"] == STATUS_HOLD
    assert {
        "GoSubjectDigestMismatch",
        "GoRepositoryIdentityMismatch",
        "GoTransparencyTimestampMissing",
        "GoOperatorClaimUnsupported",
        "GoAuthorityEscalation",
    } <= set(result["errors"])


def test_normalizer_requires_exact_subject_and_verified_timestamp(tmp_path: Path):
    subject = tmp_path / "receipt.json"
    subject.write_text('{"ok":true}\n')
    bundle = tmp_path / "bundle.json"
    bundle.write_text("{}\n")
    digest = hashlib.sha256(subject.read_bytes()).hexdigest()
    verified = [
        {
            "verificationResult": {
                "statement": {
                    "predicateType": "https://slsa.dev/provenance/v1",
                    "subject": [{"name": subject.name, "digest": {"sha256": digest}}],
                },
                "signature": {
                    "certificate": {
                        "issuer": "https://token.actions.githubusercontent.com",
                        "subjectAlternativeName": "https://github.com/johnnyvontruant/TruePanel/.github/workflows/aegis-attested-quorum-builder.yml@refs/heads/main",
                        "buildSignerURI": "https://github.com/johnnyvontruant/TruePanel/.github/workflows/aegis-attested-quorum-builder.yml@refs/heads/main",
                        "buildSignerDigest": "1" * 40,
                        "sourceRepositoryURI": "https://github.com/johnnyvontruant/TruePanel",
                        "sourceRepositoryIdentifier": "1286437406",
                        "sourceRepositoryOwnerURI": (
                            "https://github.com/johnnyvontruant"
                        ),
                        "sourceRepositoryOwnerIdentifier": "50461284",
                        "sourceRepositoryVisibilityAtSigning": "public",
                        "sourceRepositoryDigest": "1" * 40,
                        "sourceRepositoryRef": "refs/heads/main",
                        "buildConfigURI": "https://github.com/johnnyvontruant/TruePanel/.github/workflows/ci.yml@refs/heads/main",
                        "buildConfigDigest": "1" * 40,
                        "buildTrigger": "push",
                        "runInvocationURI": "https://github.com/johnnyvontruant/TruePanel/actions/runs/1/attempts/1",
                        "runnerEnvironment": "github-hosted",
                    }
                },
                "verifiedTimestamps": [{"type": "transparency-log"}],
            }
        }
    ]
    receipt = build_verification_receipt(
        verified,
        subject=subject,
        bundle=bundle,
        fulcio_oracle=_oracle(
            verified[0]["verificationResult"]["signature"]["certificate"],
            bundle,
        ),
        runner_job="policy-root-quorum-python-runner",
        workflow_run_id=1,
        workflow_run_attempt=1,
        source_sha="1" * 40,
        workflow_trigger="push",
    )
    assert receipt["subject_sha256"] == digest
    assert receipt["certificate_build_signer_digest"] == "1" * 40
    assert receipt["cryptographic_workflow_identity"] is True
    assert receipt["cryptographic_invocation_identity"] is True
    bad = copy.deepcopy(verified)
    bad[0]["verificationResult"]["verifiedTimestamps"] = []
    with pytest.raises(ValueError, match="transparency"):
        build_verification_receipt(
            bad,
            subject=subject,
            bundle=bundle,
            fulcio_oracle=_oracle(
                bad[0]["verificationResult"]["signature"]["certificate"],
                bundle,
            ),
            runner_job="policy-root-quorum-python-runner",
            workflow_run_id=1,
            workflow_run_attempt=1,
            source_sha="1" * 40,
            workflow_trigger="push",
        )
    substituted_signer = copy.deepcopy(verified)
    substituted_signer[0]["verificationResult"]["signature"]["certificate"][
        "buildSignerDigest"
    ] = "2" * 40
    with pytest.raises(ValueError, match="signer digest"):
        build_verification_receipt(
            substituted_signer,
            subject=subject,
            bundle=bundle,
            fulcio_oracle=_oracle(
                substituted_signer[0]["verificationResult"]["signature"][
                    "certificate"
                ],
                bundle,
            ),
            runner_job="policy-root-quorum-python-runner",
            workflow_run_id=1,
            workflow_run_attempt=1,
            source_sha="1" * 40,
            workflow_trigger="push",
        )


def test_checkride_is_deterministic_correlated_and_preserves_cooling_proof():
    result = run_attested_runner_consensus_checkride()
    assert result == json.loads(CHECKRIDE.read_bytes())
    measurements = result["measurements"]
    assert measurements["scenario_count"] == 28
    assert measurements["pass_count"] == 1
    assert measurements["hold_count"] == 27
    assert measurements["coverage_total"] == measurements["coverage_trusted"] == 224
    assert measurements["artifact_attestations"] == 2
    assert measurements["separately_operated_verifier_organizations"] == 0
    assert measurements["independent_alert_reduction_percent"] == 92
    assert measurements["lead_samples"] == 27
    assert measurements["unsafe_recoveries"] == 0


def test_ci_mobile_hangar_and_prior_art_contracts():
    workflow = (ROOT / ".github/workflows/ci.yml").read_text() + (
        ROOT / ".github/workflows/aegis-attested-quorum-builder.yml"
    ).read_text()
    ui = (ROOT / "truepanel/web/static/reliability-view.js").read_text()
    report = (ROOT / "docs/AEGIS_ATTESTED_RUNNER_CONSENSUS.md").read_text()
    registry = (ROOT / "truepanel/hangar/registry.json").read_text()
    for term in (
        "id-token: write",
        "attestations: write",
        "actions/attest@1e69f48acb82d1966a394da916b4c1698aa569d6",
        "gh attestation verify",
        "--deny-self-hosted-runners",
        "aegis-python-runner-attestation-v1.json",
        "aegis-go-runner-attestation-v1.json",
    ):
        assert term in workflow
    assert "Attested Runner Consensus" in ui and "224 / 224 COVERED" in ui
    assert "0 SEPARATE ORGS" in ui and "0 CRYPTO JOB IDS" in ui
    assert "@media(max-width:760px)" in ui
    assert "TP-EXP-0089" in registry
    for term in (
        "actions/attest",
        "GitHub CLI",
        "Sigstore",
        "in-toto",
        "SLSA",
        "MIT",
        "Apache-2.0",
        "rejected",
    ):
        assert term in report
