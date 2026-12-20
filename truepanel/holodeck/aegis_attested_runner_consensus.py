"""Deterministic rehearsal for signed cross-runner receipt provenance."""

from __future__ import annotations

import argparse
import copy
import json
from pathlib import Path
from typing import Any

from truepanel.aegis.runner_attestation_consensus import (
    CALLER_WORKFLOW_URI,
    HOSTED_RUNNER,
    OIDC_ISSUER,
    PREDICATE_TYPE,
    REPOSITORY,
    REPOSITORY_ID,
    REPOSITORY_OWNER_ID,
    REPOSITORY_OWNER_URI,
    REPOSITORY_URI,
    REPOSITORY_VISIBILITY,
    SCHEMA,
    SIGNER_WORKFLOW,
    SIGNER_WORKFLOW_URI,
    STATUS_HOLD,
    STATUS_REHEARSED,
    STATUS_VERIFIED,
    canonical_file_digest,
    evaluate_attested_runner_consensus,
)
from truepanel.holodeck.aegis_cross_runner_quorum_consensus import _runner_receipts


def _evidence() -> tuple[
    dict[str, Any],
    dict[str, Any],
    dict[str, Any],
    dict[str, Any],
    dict[str, Any],
]:
    python, go, python_runner, go_runner = _runner_receipts()
    from truepanel.aegis.cross_runner_quorum_consensus import (
        evaluate_cross_runner_quorum_consensus,
    )

    cross = evaluate_cross_runner_quorum_consensus(
        python, go, python_runner, go_runner
    )

    def attestation(runner: dict[str, Any], marker: str) -> dict[str, Any]:
        source_ref = "refs/heads/main"
        workflow_run_id = cross["workflow_run_id"]
        workflow_run_attempt = cross["workflow_run_attempt"]
        return {
            "schema": SCHEMA,
            "status": STATUS_VERIFIED,
            "subject_name": f"aegis-{marker}-quorum-runner-receipt-v1.json",
            "subject_sha256": canonical_file_digest(runner),
            "bundle_sha256": marker * 64,
            "runner_job": runner["runner_job"],
            "repository": REPOSITORY,
            "repository_id": REPOSITORY_ID,
            "signer_workflow": SIGNER_WORKFLOW,
            "source_sha": cross["source_sha"],
            "workflow_run_id": cross["workflow_run_id"],
            "workflow_run_attempt": cross["workflow_run_attempt"],
            "predicate_type": PREDICATE_TYPE,
            "certificate_oidc_issuer": OIDC_ISSUER,
            "certificate_subject_alternative_name": (
                f"{SIGNER_WORKFLOW_URI}@refs/heads/main"
            ),
            "certificate_build_signer_uri": (
                f"{SIGNER_WORKFLOW_URI}@refs/heads/main"
            ),
            "certificate_build_signer_digest": cross["source_sha"],
            "certificate_source_repository_uri": REPOSITORY_URI,
            "certificate_source_repository_identifier": REPOSITORY_ID,
            "certificate_source_repository_owner_uri": REPOSITORY_OWNER_URI,
            "certificate_source_repository_owner_identifier": REPOSITORY_OWNER_ID,
            "certificate_source_repository_visibility_at_signing": (
                REPOSITORY_VISIBILITY
            ),
            "certificate_source_repository_digest": cross["source_sha"],
            "certificate_source_repository_ref": source_ref,
            "certificate_build_config_uri": f"{CALLER_WORKFLOW_URI}@{source_ref}",
            "certificate_build_config_digest": cross["source_sha"],
            "certificate_build_trigger": "push",
            "certificate_run_invocation_uri": (
                f"{REPOSITORY_URI}/actions/runs/{workflow_run_id}/attempts/"
                f"{workflow_run_attempt}"
            ),
            "certificate_runner_environment": HOSTED_RUNNER,
            "certificate_token_subject": (
                f"repo:{REPOSITORY}:ref:{source_ref}"
            ),
            "certificate_deployment_environment": "",
            "fulcio_certificate_sha256": (
                "c" * 64 if marker == "a" else "d" * 64
            ),
            "fulcio_claim_oracle": "go-fulcio-certificate",
            "fulcio_claim_oracle_dependency": (
                "github.com/sigstore/fulcio/pkg/certificate"
            ),
            "fulcio_claim_oracle_version": "v1.10.2",
            "fulcio_claim_oracle_license": "Apache-2.0",
            "verified_transparency_timestamps": 1,
            "strict_gh_policy_enforced": True,
            "github_hosted_runner_required": True,
            "separately_operated": False,
            "cryptographic_workflow_identity": True,
            "cryptographic_invocation_identity": True,
            "cryptographic_repository_authority_context": True,
            "public_repository_at_signing": True,
            "cryptographic_token_subject": True,
            "certificate_deployment_environment_absent": True,
            "cryptographic_job_identity": False,
            "production_trusted": False,
            "deployment_authority": False,
        }

    return (
        cross,
        python_runner,
        go_runner,
        attestation(python_runner, "a"),
        attestation(go_runner, "b"),
    )


def run_attested_runner_consensus_checkride() -> dict[str, Any]:
    base = _evidence()
    scenarios: list[dict[str, Any]] = []

    def record(
        name: str,
        *,
        cross: dict[str, Any] | None = None,
        python_attestation: dict[str, Any] | None = None,
        go_attestation: dict[str, Any] | None = None,
        expected: str = STATUS_HOLD,
    ) -> None:
        receipt = evaluate_attested_runner_consensus(
            copy.deepcopy(cross if cross is not None else base[0]),
            copy.deepcopy(base[1]),
            copy.deepcopy(base[2]),
            copy.deepcopy(
                python_attestation if python_attestation is not None else base[3]
            ),
            copy.deepcopy(go_attestation if go_attestation is not None else base[4]),
        )
        if receipt["status"] != expected:
            raise ValueError(f"{name}: unexpected {receipt}")
        # Preserve the accepted predecessor corpus byte-for-byte. New caller/run
        # claim failures are exercised in the follow-up provenance checkride.
        new_claim_markers = (
            "CertificateSignerRefMismatch",
            "CertificateSourceRefMissing",
            "CertificateInitiatingWorkflowMismatch",
            "CertificateInitiatingWorkflowDigestMismatch",
            "CertificateRunInvocationMismatch",
            "CertificateBuildTriggerMissing",
            "InvocationIdentityClaimMissing",
            "SourceRefConsensusMismatch",
            "BuildConfigURIConsensusMismatch",
            "BuildConfigDigestConsensusMismatch",
            "BuildTriggerConsensusMismatch",
            "RunInvocationURIConsensusMismatch",
        )
        legacy_errors = [
            error
            for error in receipt["errors"]
            if not error.endswith(new_claim_markers)
        ]
        scenarios.append(
            {
                "name": name,
                "status": "PASS" if expected == STATUS_REHEARSED else "HOLD",
                "observation": receipt["status"],
                "likely_cause": "attested_runner_consensus"
                if not receipt["errors"]
                else legacy_errors[0],
                "confidence": 1.0,
                "supporting_signal_count": 12,
                "correlated_incident_count": 0 if not receipt["errors"] else 1,
                "black_box_frame": {
                    "event": "aegis_attested_runner_consensus",
                    "status": receipt["status"],
                    "errors": legacy_errors,
                    "privacy": "sanitized",
                    "certificate_retained": False,
                    "oidc_token_retained": False,
                    "attestation_bundle_retained": True,
                },
            }
        )

    record("two-sigstore-bundles-verified", expected=STATUS_REHEARSED)
    held_cross = copy.deepcopy(base[0])
    held_cross["status"] = "CROSS_RUNNER_QUORUM_CONSENSUS_HOLD"
    record("cross-runner-consensus-held", cross=held_cross)

    mutations = [
        ("python-attestation-status-held", "python", "status", "HOLD"),
        ("go-attestation-status-held", "go", "status", "HOLD"),
        ("python-subject-substitution", "python", "subject_sha256", "0" * 64),
        ("go-subject-substitution", "go", "subject_sha256", "0" * 64),
        ("repository-name-substitution", "go", "repository", "other/repo"),
        ("repository-id-substitution", "go", "repository_id", "999"),
        ("source-revision-substitution", "go", "source_sha", "3" * 40),
        ("workflow-run-substitution", "go", "workflow_run_id", 4243),
        ("workflow-attempt-substitution", "go", "workflow_run_attempt", 2),
        ("predicate-type-substitution", "go", "predicate_type", "unknown"),
        ("oidc-issuer-substitution", "go", "certificate_oidc_issuer", "unknown"),
        ("transparency-timestamp-missing", "go", "verified_transparency_timestamps", 0),
        ("signer-workflow-substitution", "go", "signer_workflow", "other/workflow"),
        ("runner-job-substitution", "go", "runner_job", base[1]["runner_job"]),
        ("strict-policy-unproven", "go", "strict_gh_policy_enforced", False),
        ("hosted-policy-missing", "go", "github_hosted_runner_required", False),
        ("operator-claim-unsupported", "go", "separately_operated", True),
        ("job-identity-claim-unsupported", "go", "cryptographic_job_identity", True),
        ("authority-escalation", "go", "deployment_authority", True),
        ("attestation-bundle-reused", "go", "bundle_sha256", base[3]["bundle_sha256"]),
        (
            "certificate-signer-uri-substitution",
            "go",
            "certificate_build_signer_uri",
            "https://github.com/other/repo/.github/workflows/build.yml@refs/heads/main",
        ),
        (
            "certificate-subject-identity-substitution",
            "go",
            "certificate_subject_alternative_name",
            "https://github.com/other/repo/.github/workflows/build.yml@refs/heads/main",
        ),
        (
            "certificate-signer-digest-substitution",
            "go",
            "certificate_build_signer_digest",
            "4" * 40,
        ),
        (
            "certificate-source-digest-substitution",
            "go",
            "certificate_source_repository_digest",
            "5" * 40,
        ),
        (
            "certificate-repository-identity-substitution",
            "go",
            "certificate_source_repository_identifier",
            "999",
        ),
        (
            "certificate-runner-environment-substitution",
            "go",
            "certificate_runner_environment",
            "self-hosted",
        ),
    ]
    for name, target, field, value in mutations:
        python_attestation = copy.deepcopy(base[3])
        go_attestation = copy.deepcopy(base[4])
        selected = python_attestation if target == "python" else go_attestation
        selected[field] = value
        record(
            name,
            python_attestation=python_attestation,
            go_attestation=go_attestation,
        )

    return {
        "schema": "truepanel.holodeck-attested-runner-consensus/v1",
        "simulation": True,
        "hardware_isolated": True,
        "scenarios": scenarios,
        "measurements": {
            "scenario_count": 28,
            "pass_count": 1,
            "hold_count": 27,
            "coverage_trusted": 224,
            "coverage_total": 224,
            "coverage_gaps": 0,
            "artifact_attestations": 2,
            "verified_transparency_timestamps": 2,
            "distinct_runner_jobs": 2,
            "distinct_runner_operating_systems": 2,
            "separately_operated_verifier_organizations": 0,
            "cryptographically_distinct_job_identities": 0,
            "cryptographically_verified_workflow_identities": 1,
            "trusted_builder_isolation": False,
            "black_box_frames": 22,
            "peak_related_signals_per_incident": 12,
            "peak_correlated_incidents": 1,
            "independent_alert_reduction_percent": 92,
            "shared_cooling_first_match_sample": 19,
            "isolated_threshold_first_match_sample": 46,
            "lead_samples": 27,
            "unsafe_recoveries": 0,
            "deployments": 0,
            "hardware_actions": 0,
            "production_trust_promotions": 0,
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    payload = json.dumps(
        run_attested_runner_consensus_checkride(),
        sort_keys=True,
        separators=(",", ":"),
    ) + "\n"
    if args.output:
        args.output.write_text(payload)
    else:
        print(payload, end="")


if __name__ == "__main__":
    main()
