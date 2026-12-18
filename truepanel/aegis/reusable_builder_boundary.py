"""Fail-closed readiness policy for a reusable attestation builder."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any, Final

from .runner_attestation_consensus import STATUS_REHEARSED as ATTESTED_REHEARSED

SCHEMA: Final = "truepanel.aegis-reusable-builder-boundary/v1"
STATUS_REHEARSED: Final = "REUSABLE_BUILDER_BOUNDARY_REHEARSED"
STATUS_HOLD: Final = "REUSABLE_BUILDER_BOUNDARY_HOLD"
BUILDER_WORKFLOW: Final = (
    "johnnyvontruant/TruePanel/.github/workflows/"
    "aegis-attested-quorum-builder.yml"
)


def evaluate_reusable_builder_boundary(
    attested_consensus: dict[str, Any],
    *,
    signer_workflow: str,
    builder_workflow_sha: str,
    expected_workflow_sha: str,
    source_sha: str,
    same_repository: bool,
    immutable_reference: bool,
    protected_workflow: bool,
    separately_administered: bool,
    deployment_authority: bool = False,
) -> dict[str, Any]:
    """Evaluate reusable-workflow identity without overstating trust.

    A same-repository local workflow is useful separation of policy from the
    caller, but pull-request authors control both files at the same revision.
    Trusted-builder isolation therefore remains false until the workflow is
    immutable, protected and separately administered.
    """

    errors: list[str] = []
    checks = (
        (
            attested_consensus.get("status") == ATTESTED_REHEARSED,
            "AttestedConsensusHeld",
        ),
        (signer_workflow == BUILDER_WORKFLOW, "SignerWorkflowMismatch"),
        (
            attested_consensus.get("cryptographic_workflow_identity") is True,
            "CryptographicWorkflowIdentityMissing",
        ),
        (
            attested_consensus.get("cryptographic_invocation_identity") is True,
            "CryptographicInvocationIdentityMissing",
        ),
        (
            builder_workflow_sha == expected_workflow_sha,
            "BuilderWorkflowDigestMismatch",
        ),
        (
            builder_workflow_sha
            == attested_consensus.get("certificate_build_signer_digest"),
            "CertificateBuilderWorkflowDigestMismatch",
        ),
        (
            attested_consensus.get("certificate_build_signer_uri", "").startswith(
                f"https://github.com/{signer_workflow}@"
            ),
            "CertificateSignerWorkflowMismatch",
        ),
        (
            source_sha == attested_consensus.get("source_sha"),
            "SourceRevisionMismatch",
        ),
        (not deployment_authority, "AuthorityEscalation"),
    )
    errors.extend(error for passed, error in checks if not passed)

    trusted_builder_isolation = all(
        (
            not same_repository,
            immutable_reference,
            protected_workflow,
            separately_administered,
            not errors,
        )
    )
    gaps = []
    if same_repository:
        gaps.append("SameRepositoryCallerControl")
    if not immutable_reference:
        gaps.append("ImmutableWorkflowReferenceMissing")
    if not protected_workflow:
        gaps.append("ProtectedWorkflowUnverified")
    if not separately_administered:
        gaps.append("IndependentAdministrationMissing")

    return {
        "schema": SCHEMA,
        "status": STATUS_HOLD if errors else STATUS_REHEARSED,
        "signer_workflow": signer_workflow,
        "builder_workflow_sha": builder_workflow_sha,
        "source_sha": source_sha,
        "reusable_workflow_identity_verified": not errors,
        "cryptographic_workflow_claims_verified": not errors,
        "cryptographic_invocation_claims_verified": not errors,
        "certificate_build_signer_uri": attested_consensus.get(
            "certificate_build_signer_uri"
        ),
        "certificate_build_signer_digest": attested_consensus.get(
            "certificate_build_signer_digest"
        ),
        "certificate_build_config_uri": attested_consensus.get(
            "certificate_build_config_uri"
        ),
        "certificate_build_config_digest": attested_consensus.get(
            "certificate_build_config_digest"
        ),
        "certificate_build_trigger": attested_consensus.get(
            "certificate_build_trigger"
        ),
        "certificate_run_invocation_uri": attested_consensus.get(
            "certificate_run_invocation_uri"
        ),
        "same_repository": same_repository,
        "immutable_reference": immutable_reference,
        "protected_workflow": protected_workflow,
        "separately_administered": separately_administered,
        "trusted_builder_isolation": trusted_builder_isolation,
        "trust_promotion_ready": trusted_builder_isolation,
        "coverage_gaps": gaps,
        "errors": sorted(set(errors)),
        "production_trusted": False,
        "deployment_authority": False,
        "runtime_dependency": False,
        "unsafe_acceptances": 0,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--attested-consensus", type=Path, required=True)
    parser.add_argument("--signer-workflow", required=True)
    parser.add_argument("--builder-workflow-sha", required=True)
    parser.add_argument("--expected-workflow-sha", required=True)
    parser.add_argument("--source-sha", required=True)
    parser.add_argument("--same-repository", action="store_true")
    parser.add_argument("--immutable-reference", action="store_true")
    parser.add_argument("--protected-workflow", action="store_true")
    parser.add_argument("--separately-administered", action="store_true")
    parser.add_argument("--deployment-authority", action="store_true")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = evaluate_reusable_builder_boundary(
        json.loads(args.attested_consensus.read_bytes()),
        signer_workflow=args.signer_workflow,
        builder_workflow_sha=args.builder_workflow_sha,
        expected_workflow_sha=args.expected_workflow_sha,
        source_sha=args.source_sha,
        same_repository=args.same_repository,
        immutable_reference=args.immutable_reference,
        protected_workflow=args.protected_workflow,
        separately_administered=args.separately_administered,
        deployment_authority=args.deployment_authority,
    )
    args.output.write_text(
        json.dumps(result, sort_keys=True, separators=(",", ":")) + "\n"
    )


if __name__ == "__main__":
    main()
