"""Fail-closed policy for Sigstore-attested cross-runner receipts."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import Any, Final

from .cross_runner_quorum_consensus import (
    STATUS_REHEARSED as CROSS_RUNNER_REHEARSED,
)
from .fulcio_claim_policy import appraise_fulcio_claim_oracle

SCHEMA: Final = "truepanel.aegis-runner-attestation-verification/v1"
STATUS_VERIFIED: Final = "RUNNER_ARTIFACT_ATTESTATION_VERIFIED"
STATUS_REHEARSED: Final = "ATTESTED_RUNNER_CONSENSUS_REHEARSED"
STATUS_HOLD: Final = "ATTESTED_RUNNER_CONSENSUS_HOLD"
PREDICATE_TYPE: Final = "https://slsa.dev/provenance/v1"
OIDC_ISSUER: Final = "https://token.actions.githubusercontent.com"
SIGNER_WORKFLOW: Final = (
    "johnnyvontruant/TruePanel/.github/workflows/"
    "aegis-attested-quorum-builder.yml"
)
REPOSITORY: Final = "johnnyvontruant/TruePanel"
REPOSITORY_ID: Final = "1286437406"
REPOSITORY_URI: Final = f"https://github.com/{REPOSITORY}"
REPOSITORY_OWNER_URI: Final = "https://github.com/johnnyvontruant"
REPOSITORY_OWNER_ID: Final = "50461284"
REPOSITORY_VISIBILITY: Final = "public"
SIGNER_WORKFLOW_URI: Final = f"https://github.com/{SIGNER_WORKFLOW}"
CALLER_WORKFLOW: Final = "johnnyvontruant/TruePanel/.github/workflows/ci.yml"
CALLER_WORKFLOW_URI: Final = f"https://github.com/{CALLER_WORKFLOW}"
HOSTED_RUNNER: Final = "github-hosted"


def canonical_file_digest(value: dict[str, Any]) -> str:
    """Digest the exact compact JSON-plus-newline receipt representation."""

    payload = json.dumps(value, sort_keys=True, separators=(",", ":")) + "\n"
    return hashlib.sha256(payload.encode()).hexdigest()


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def build_verification_receipt(
    gh_result: list[dict[str, Any]],
    *,
    subject: Path,
    bundle: Path,
    fulcio_oracle: dict[str, Any],
    runner_job: str,
    workflow_run_id: int,
    workflow_run_attempt: int,
    source_sha: str,
    workflow_trigger: str,
) -> dict[str, Any]:
    """Normalize a successful strict ``gh attestation verify`` result.

    The caller must invoke GitHub CLI with repository, signer-workflow,
    source-digest, predicate-type, OIDC-issuer and hosted-runner policy flags.
    This adapter independently binds the verified statement to the exact local
    subject bytes and preserves only policy-relevant, non-secret evidence.
    """

    subject_sha = _sha256(subject)
    matches: list[dict[str, Any]] = []
    timestamp_count = 0
    for item in gh_result:
        result = item.get("verificationResult", {})
        statement = result.get("statement", {})
        if statement.get("predicateType") != PREDICATE_TYPE:
            continue
        subjects = statement.get("subject", [])
        if any(
            candidate.get("digest", {}).get("sha256") == subject_sha
            for candidate in subjects
            if isinstance(candidate, dict)
        ):
            matches.append(result)
            timestamp_count += len(result.get("verifiedTimestamps", []))
    if len(matches) != 1:
        raise ValueError("exactly one verified SLSA subject must match local bytes")
    if timestamp_count < 1:
        raise ValueError("verified transparency timestamp is required")
    if workflow_run_id <= 0 or workflow_run_attempt <= 0:
        raise ValueError("workflow identity must be positive")

    certificate = matches[0].get("signature", {}).get("certificate", {})
    build_signer_uri = certificate.get("buildSignerURI", "")
    source_ref = certificate.get("sourceRepositoryRef", "")
    build_config_uri = certificate.get("buildConfigURI", "")
    run_invocation_uri = certificate.get("runInvocationURI", "")
    expected_invocation_uri = (
        f"{REPOSITORY_URI}/actions/runs/{workflow_run_id}/attempts/"
        f"{workflow_run_attempt}"
    )
    certificate_checks = (
        (certificate.get("issuer") == OIDC_ISSUER, "certificate issuer mismatch"),
        (
            build_signer_uri.startswith(f"{SIGNER_WORKFLOW_URI}@"),
            "certificate signer workflow mismatch",
        ),
        (
            certificate.get("subjectAlternativeName") == build_signer_uri,
            "certificate subject identity mismatch",
        ),
        (
            certificate.get("buildSignerDigest") == source_sha,
            "certificate signer digest mismatch",
        ),
        (
            certificate.get("sourceRepositoryURI") == REPOSITORY_URI,
            "certificate source repository mismatch",
        ),
        (
            certificate.get("sourceRepositoryIdentifier") == REPOSITORY_ID,
            "certificate repository identity mismatch",
        ),
        (
            certificate.get("sourceRepositoryOwnerURI") == REPOSITORY_OWNER_URI,
            "certificate repository owner mismatch",
        ),
        (
            certificate.get("sourceRepositoryOwnerIdentifier")
            == REPOSITORY_OWNER_ID,
            "certificate repository owner identity mismatch",
        ),
        (
            certificate.get("sourceRepositoryVisibilityAtSigning")
            == REPOSITORY_VISIBILITY,
            "certificate repository visibility mismatch",
        ),
        (
            certificate.get("sourceRepositoryDigest") == source_sha,
            "certificate source digest mismatch",
        ),
        (
            certificate.get("runnerEnvironment") == HOSTED_RUNNER,
            "certificate runner environment mismatch",
        ),
        (bool(source_ref), "certificate source ref missing"),
        (
            build_signer_uri == f"{SIGNER_WORKFLOW_URI}@{source_ref}",
            "certificate signer ref mismatch",
        ),
        (
            build_config_uri == f"{CALLER_WORKFLOW_URI}@{source_ref}",
            "certificate initiating workflow mismatch",
        ),
        (
            certificate.get("buildConfigDigest") == source_sha,
            "certificate initiating workflow digest mismatch",
        ),
        (
            certificate.get("buildTrigger") == workflow_trigger,
            "certificate workflow trigger mismatch",
        ),
        (
            run_invocation_uri == expected_invocation_uri,
            "certificate run invocation mismatch",
        ),
    )
    for passed, error in certificate_checks:
        if not passed:
            raise ValueError(error)

    fulcio = appraise_fulcio_claim_oracle(
        fulcio_oracle,
        bundle=bundle,
        certificate=certificate,
        repository=REPOSITORY,
        workflow_trigger=workflow_trigger,
    )

    return {
        "schema": SCHEMA,
        "status": STATUS_VERIFIED,
        "subject_name": subject.name,
        "subject_sha256": subject_sha,
        "bundle_sha256": _sha256(bundle),
        "runner_job": runner_job,
        "repository": REPOSITORY,
        "repository_id": REPOSITORY_ID,
        "signer_workflow": SIGNER_WORKFLOW,
        "source_sha": source_sha,
        "workflow_run_id": workflow_run_id,
        "workflow_run_attempt": workflow_run_attempt,
        "predicate_type": PREDICATE_TYPE,
        "certificate_oidc_issuer": OIDC_ISSUER,
        "certificate_subject_alternative_name": build_signer_uri,
        "certificate_build_signer_uri": build_signer_uri,
        "certificate_build_signer_digest": certificate["buildSignerDigest"],
        "certificate_source_repository_uri": certificate["sourceRepositoryURI"],
        "certificate_source_repository_identifier": certificate[
            "sourceRepositoryIdentifier"
        ],
        "certificate_source_repository_owner_uri": certificate[
            "sourceRepositoryOwnerURI"
        ],
        "certificate_source_repository_owner_identifier": certificate[
            "sourceRepositoryOwnerIdentifier"
        ],
        "certificate_source_repository_visibility_at_signing": certificate[
            "sourceRepositoryVisibilityAtSigning"
        ],
        "certificate_source_repository_digest": certificate[
            "sourceRepositoryDigest"
        ],
        "certificate_source_repository_ref": certificate.get(
            "sourceRepositoryRef", ""
        ),
        "certificate_build_config_uri": build_config_uri,
        "certificate_build_config_digest": certificate["buildConfigDigest"],
        "certificate_build_trigger": certificate["buildTrigger"],
        "certificate_run_invocation_uri": run_invocation_uri,
        "certificate_runner_environment": certificate["runnerEnvironment"],
        "certificate_token_subject": fulcio["token_subject"],
        "certificate_deployment_environment": fulcio["deployment_environment"],
        "fulcio_certificate_sha256": fulcio["certificate_sha256"],
        "fulcio_claim_oracle": fulcio["oracle"],
        "fulcio_claim_oracle_dependency": fulcio["dependency"],
        "fulcio_claim_oracle_version": fulcio["dependency_version"],
        "fulcio_claim_oracle_license": fulcio["dependency_license"],
        "verified_transparency_timestamps": timestamp_count,
        "strict_gh_policy_enforced": True,
        "github_hosted_runner_required": True,
        "separately_operated": False,
        "cryptographic_workflow_identity": True,
        "cryptographic_invocation_identity": True,
        "cryptographic_repository_authority_context": True,
        "public_repository_at_signing": True,
        "cryptographic_token_subject": fulcio["cryptographic_token_subject"],
        "certificate_deployment_environment_absent": fulcio[
            "certificate_deployment_environment_absent"
        ],
        "cryptographic_job_identity": False,
        "production_trusted": False,
        "deployment_authority": False,
    }


def evaluate_attested_runner_consensus(
    cross_runner: dict[str, Any],
    python_runner: dict[str, Any],
    go_runner: dict[str, Any],
    python_attestation: dict[str, Any],
    go_attestation: dict[str, Any],
) -> dict[str, Any]:
    """Require two exact signed subjects without inflating trust claims."""

    errors = (
        []
        if cross_runner.get("status") == CROSS_RUNNER_REHEARSED
        else ["CrossRunnerConsensusHeld"]
    )
    pairs = (
        ("Python", python_runner, python_attestation),
        ("Go", go_runner, go_attestation),
    )
    for label, runner, attestation in pairs:
        expected_job = runner.get("runner_job")
        checks = (
            (attestation.get("schema") == SCHEMA, "SchemaInvalid"),
            (attestation.get("status") == STATUS_VERIFIED, "StatusInvalid"),
            (
                attestation.get("subject_sha256") == canonical_file_digest(runner),
                "SubjectDigestMismatch",
            ),
            (attestation.get("runner_job") == expected_job, "RunnerJobMismatch"),
            (attestation.get("repository") == REPOSITORY, "RepositoryMismatch"),
            (
                attestation.get("repository_id") == REPOSITORY_ID,
                "RepositoryIdentityMismatch",
            ),
            (
                attestation.get("signer_workflow") == SIGNER_WORKFLOW,
                "SignerWorkflowMismatch",
            ),
            (
                attestation.get("source_sha") == cross_runner.get("source_sha"),
                "SourceRevisionMismatch",
            ),
            (
                attestation.get("workflow_run_id")
                == cross_runner.get("workflow_run_id"),
                "WorkflowRunMismatch",
            ),
            (
                attestation.get("workflow_run_attempt")
                == cross_runner.get("workflow_run_attempt"),
                "WorkflowAttemptMismatch",
            ),
            (
                attestation.get("predicate_type") == PREDICATE_TYPE,
                "PredicateTypeMismatch",
            ),
            (
                attestation.get("certificate_oidc_issuer") == OIDC_ISSUER,
                "OIDCIssuerMismatch",
            ),
            (
                attestation.get("certificate_build_signer_uri", "").startswith(
                    f"{SIGNER_WORKFLOW_URI}@"
                ),
                "CertificateSignerWorkflowMismatch",
            ),
            (
                attestation.get("certificate_subject_alternative_name")
                == attestation.get("certificate_build_signer_uri"),
                "CertificateSubjectIdentityMismatch",
            ),
            (
                attestation.get("certificate_build_signer_digest")
                == cross_runner.get("source_sha"),
                "CertificateSignerDigestMismatch",
            ),
            (
                attestation.get("certificate_source_repository_uri")
                == REPOSITORY_URI,
                "CertificateSourceRepositoryMismatch",
            ),
            (
                attestation.get("certificate_source_repository_identifier")
                == REPOSITORY_ID,
                "CertificateRepositoryIdentityMismatch",
            ),
            (
                attestation.get("certificate_source_repository_owner_uri")
                == REPOSITORY_OWNER_URI,
                "CertificateRepositoryOwnerMismatch",
            ),
            (
                attestation.get("certificate_source_repository_owner_identifier")
                == REPOSITORY_OWNER_ID,
                "CertificateRepositoryOwnerIdentityMismatch",
            ),
            (
                attestation.get(
                    "certificate_source_repository_visibility_at_signing"
                )
                == REPOSITORY_VISIBILITY,
                "CertificateRepositoryVisibilityMismatch",
            ),
            (
                attestation.get("certificate_source_repository_digest")
                == cross_runner.get("source_sha"),
                "CertificateSourceDigestMismatch",
            ),
            (
                attestation.get("certificate_runner_environment") == HOSTED_RUNNER,
                "CertificateRunnerEnvironmentMismatch",
            ),
            (
                bool(attestation.get("certificate_source_repository_ref")),
                "CertificateSourceRefMissing",
            ),
            (
                attestation.get("certificate_build_signer_uri")
                == (
                    f"{SIGNER_WORKFLOW_URI}@"
                    f"{attestation.get('certificate_source_repository_ref')}"
                ),
                "CertificateSignerRefMismatch",
            ),
            (
                attestation.get("certificate_build_config_uri")
                == (
                    f"{CALLER_WORKFLOW_URI}@"
                    f"{attestation.get('certificate_source_repository_ref')}"
                ),
                "CertificateInitiatingWorkflowMismatch",
            ),
            (
                attestation.get("certificate_build_config_digest")
                == cross_runner.get("source_sha"),
                "CertificateInitiatingWorkflowDigestMismatch",
            ),
            (
                attestation.get("certificate_run_invocation_uri")
                == (
                    f"{REPOSITORY_URI}/actions/runs/"
                    f"{cross_runner.get('workflow_run_id')}/attempts/"
                    f"{cross_runner.get('workflow_run_attempt')}"
                ),
                "CertificateRunInvocationMismatch",
            ),
            (
                bool(attestation.get("certificate_build_trigger")),
                "CertificateBuildTriggerMissing",
            ),
            (
                attestation.get("cryptographic_invocation_identity") is True,
                "InvocationIdentityClaimMissing",
            ),
            (
                attestation.get("cryptographic_repository_authority_context")
                is True,
                "RepositoryAuthorityContextClaimMissing",
            ),
            (
                attestation.get("public_repository_at_signing") is True,
                "PublicRepositoryClaimMissing",
            ),
            (
                attestation.get("certificate_token_subject")
                == (
                    f"repo:{REPOSITORY}:pull_request"
                    if attestation.get("certificate_build_trigger")
                    == "pull_request"
                    else (
                        f"repo:{REPOSITORY}:ref:"
                        f"{attestation.get('certificate_source_repository_ref')}"
                    )
                ),
                "CertificateTokenSubjectMismatch",
            ),
            (
                attestation.get("certificate_deployment_environment") == "",
                "CertificateDeploymentEnvironmentUnexpected",
            ),
            (
                attestation.get("cryptographic_token_subject") is True,
                "TokenSubjectClaimMissing",
            ),
            (
                attestation.get("certificate_deployment_environment_absent")
                is True,
                "DeploymentEnvironmentAbsenceClaimMissing",
            ),
            (
                attestation.get("fulcio_claim_oracle")
                == "go-fulcio-certificate"
                and attestation.get("fulcio_claim_oracle_dependency")
                == "github.com/sigstore/fulcio/pkg/certificate"
                and attestation.get("fulcio_claim_oracle_version") == "v1.10.2"
                and attestation.get("fulcio_claim_oracle_license")
                == "Apache-2.0",
                "FulcioClaimOracleUnpinned",
            ),
            (
                attestation.get("cryptographic_workflow_identity") is True,
                "WorkflowIdentityClaimMissing",
            ),
            (
                attestation.get("verified_transparency_timestamps", 0) >= 1,
                "TransparencyTimestampMissing",
            ),
            (
                attestation.get("strict_gh_policy_enforced") is True,
                "StrictVerificationUnproven",
            ),
            (
                attestation.get("github_hosted_runner_required") is True,
                "HostedRunnerPolicyMissing",
            ),
            (
                attestation.get("separately_operated") is False,
                "OperatorClaimUnsupported",
            ),
            (
                attestation.get("cryptographic_job_identity") is False,
                "JobIdentityClaimUnsupported",
            ),
            (
                attestation.get("production_trusted") is False
                and attestation.get("deployment_authority") is False,
                "AuthorityEscalation",
            ),
        )
        for passed, error in checks:
            if not passed:
                errors.append(f"{label}{error}")

    if python_attestation.get("bundle_sha256") == go_attestation.get("bundle_sha256"):
        errors.append("AttestationBundleNotDistinct")
    if python_attestation.get("fulcio_certificate_sha256") == go_attestation.get(
        "fulcio_certificate_sha256"
    ):
        errors.append("FulcioCertificateNotDistinct")
    for field, error in (
        ("certificate_build_signer_uri", "SignerURIConsensusMismatch"),
        ("certificate_build_signer_digest", "SignerDigestConsensusMismatch"),
        ("certificate_source_repository_digest", "SourceDigestConsensusMismatch"),
        ("certificate_source_repository_ref", "SourceRefConsensusMismatch"),
        (
            "certificate_source_repository_owner_uri",
            "RepositoryOwnerURIConsensusMismatch",
        ),
        (
            "certificate_source_repository_owner_identifier",
            "RepositoryOwnerIdentifierConsensusMismatch",
        ),
        (
            "certificate_source_repository_visibility_at_signing",
            "RepositoryVisibilityConsensusMismatch",
        ),
        ("certificate_build_config_uri", "BuildConfigURIConsensusMismatch"),
        ("certificate_build_config_digest", "BuildConfigDigestConsensusMismatch"),
        ("certificate_build_trigger", "BuildTriggerConsensusMismatch"),
        ("certificate_run_invocation_uri", "RunInvocationURIConsensusMismatch"),
        ("certificate_token_subject", "TokenSubjectConsensusMismatch"),
        (
            "certificate_deployment_environment",
            "DeploymentEnvironmentConsensusMismatch",
        ),
        ("fulcio_claim_oracle_version", "FulcioOracleVersionConsensusMismatch"),
    ):
        if python_attestation.get(field) != go_attestation.get(field):
            errors.append(error)

    errors = sorted(set(errors))
    return {
        "schema": "truepanel.aegis-attested-runner-consensus-receipt/v1",
        "status": STATUS_HOLD if errors else STATUS_REHEARSED,
        "source_sha": cross_runner.get("source_sha"),
        "workflow_run_id": cross_runner.get("workflow_run_id"),
        "workflow_run_attempt": cross_runner.get("workflow_run_attempt"),
        "artifact_attestations": 2,
        "verified_transparency_timestamps": sum(
            int(item.get("verified_transparency_timestamps", 0))
            for item in (python_attestation, go_attestation)
        ),
        "signed_subjects": sorted(
            [
                python_attestation.get("subject_sha256"),
                go_attestation.get("subject_sha256"),
            ]
        ),
        "separately_operated_verifier_organizations": 0,
        "cryptographically_distinct_job_identities": 0,
        "trusted_builder_isolation": False,
        "cryptographic_workflow_identity": not errors,
        "cryptographic_invocation_identity": not errors,
        "cryptographic_repository_authority_context": not errors,
        "certificate_build_signer_uri": python_attestation.get(
            "certificate_build_signer_uri"
        ),
        "certificate_build_signer_digest": python_attestation.get(
            "certificate_build_signer_digest"
        ),
        "certificate_build_config_uri": python_attestation.get(
            "certificate_build_config_uri"
        ),
        "certificate_build_config_digest": python_attestation.get(
            "certificate_build_config_digest"
        ),
        "certificate_build_trigger": python_attestation.get(
            "certificate_build_trigger"
        ),
        "certificate_run_invocation_uri": python_attestation.get(
            "certificate_run_invocation_uri"
        ),
        "certificate_source_repository_ref": python_attestation.get(
            "certificate_source_repository_ref"
        ),
        "certificate_source_repository_owner_uri": python_attestation.get(
            "certificate_source_repository_owner_uri"
        ),
        "certificate_source_repository_owner_identifier": python_attestation.get(
            "certificate_source_repository_owner_identifier"
        ),
        "certificate_source_repository_visibility_at_signing": (
            python_attestation.get(
                "certificate_source_repository_visibility_at_signing"
            )
        ),
        "certificate_token_subject": python_attestation.get(
            "certificate_token_subject"
        ),
        "certificate_deployment_environment": python_attestation.get(
            "certificate_deployment_environment"
        ),
        "cryptographic_token_subject": not errors,
        "certificate_deployment_environment_absent": not errors,
        "fulcio_claim_oracle": python_attestation.get("fulcio_claim_oracle"),
        "fulcio_claim_oracle_version": python_attestation.get(
            "fulcio_claim_oracle_version"
        ),
        "errors": errors,
        "production_trusted": False,
        "deployment_authority": False,
        "runtime_dependency": False,
        "unsafe_acceptances": 0,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    subparsers = parser.add_subparsers(dest="command", required=True)
    normalize = subparsers.add_parser("normalize")
    normalize.add_argument("--gh-result", type=Path, required=True)
    normalize.add_argument("--subject", type=Path, required=True)
    normalize.add_argument("--bundle", type=Path, required=True)
    normalize.add_argument("--fulcio-oracle", type=Path, required=True)
    normalize.add_argument("--runner-job", required=True)
    normalize.add_argument("--workflow-run-id", type=int, required=True)
    normalize.add_argument("--workflow-run-attempt", type=int, required=True)
    normalize.add_argument("--source-sha", required=True)
    normalize.add_argument("--workflow-trigger", required=True)
    normalize.add_argument("--output", type=Path, required=True)
    verify = subparsers.add_parser("verify")
    for name in (
        "cross-runner",
        "python-runner",
        "go-runner",
        "python-attestation",
        "go-attestation",
    ):
        verify.add_argument(f"--{name}", type=Path, required=True)
    verify.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.command == "normalize":
        result = build_verification_receipt(
            json.loads(args.gh_result.read_bytes()),
            subject=args.subject,
            bundle=args.bundle,
            fulcio_oracle=json.loads(args.fulcio_oracle.read_bytes()),
            runner_job=args.runner_job,
            workflow_run_id=args.workflow_run_id,
            workflow_run_attempt=args.workflow_run_attempt,
            source_sha=args.source_sha,
            workflow_trigger=args.workflow_trigger,
        )
    else:
        result = evaluate_attested_runner_consensus(
            json.loads(args.cross_runner.read_bytes()),
            json.loads(args.python_runner.read_bytes()),
            json.loads(args.go_runner.read_bytes()),
            json.loads(args.python_attestation.read_bytes()),
            json.loads(args.go_attestation.read_bytes()),
        )
    args.output.write_text(
        json.dumps(result, sort_keys=True, separators=(",", ":")) + "\n"
    )
    if args.command == "verify" and result["status"] != STATUS_REHEARSED:
        raise SystemExit(f"attested runner consensus held: {result['errors']}")


if __name__ == "__main__":
    main()
