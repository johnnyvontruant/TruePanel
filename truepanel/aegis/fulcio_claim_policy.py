"""TruePanel policy adapter for the replaceable Fulcio certificate oracle."""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any, Final

SCHEMA: Final = "truepanel.fulcio-certificate-oracle/v1"
STATUS_PARSED: Final = "FULCIO_CERTIFICATE_CLAIMS_PARSED"
ORACLE: Final = "go-fulcio-certificate"
DEPENDENCY: Final = "github.com/sigstore/fulcio/pkg/certificate"
DEPENDENCY_VERSION: Final = "v1.10.2"
DEPENDENCY_LICENSE: Final = "Apache-2.0"


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def expected_token_subject(
    repository: str,
    *,
    workflow_trigger: str,
    source_ref: str,
) -> str:
    """Return the narrow GitHub Actions subject accepted by this policy."""

    if workflow_trigger == "pull_request":
        return f"repo:{repository}:pull_request"
    if workflow_trigger == "push" and source_ref.startswith("refs/"):
        return f"repo:{repository}:ref:{source_ref}"
    raise ValueError("workflow trigger has no approved token-subject policy")


def appraise_fulcio_claim_oracle(
    oracle: dict[str, Any],
    *,
    bundle: Path,
    certificate: dict[str, Any],
    repository: str,
    workflow_trigger: str,
) -> dict[str, Any]:
    """Bind parsed OIDs to the exact bundle already verified by GitHub CLI."""

    source_ref = certificate.get("sourceRepositoryRef", "")
    expected_subject = expected_token_subject(
        repository,
        workflow_trigger=workflow_trigger,
        source_ref=source_ref,
    )
    checks = (
        (oracle.get("schema") == SCHEMA, "Fulcio oracle schema mismatch"),
        (oracle.get("status") == STATUS_PARSED, "Fulcio oracle status mismatch"),
        (oracle.get("oracle") == ORACLE, "Fulcio oracle identity mismatch"),
        (oracle.get("wrapper") == "truepanel-owned", "Fulcio wrapper mismatch"),
        (oracle.get("dependency") == DEPENDENCY, "Fulcio dependency mismatch"),
        (
            oracle.get("dependency_version") == DEPENDENCY_VERSION,
            "Fulcio dependency version mismatch",
        ),
        (
            oracle.get("dependency_license") == DEPENDENCY_LICENSE,
            "Fulcio dependency license mismatch",
        ),
        (oracle.get("bundle_sha256") == _sha256(bundle), "Fulcio bundle mismatch"),
        (
            isinstance(oracle.get("certificate_sha256"), str)
            and len(oracle["certificate_sha256"]) == 64,
            "Fulcio certificate digest invalid",
        ),
        (oracle.get("network_calls") == 0, "Fulcio oracle network access detected"),
        (
            oracle.get("signature_verified") is False,
            "Fulcio parser overstated signature verification",
        ),
        (
            oracle.get("runtime_dependency") is False,
            "Fulcio parser became a runtime dependency",
        ),
        (
            oracle.get("production_trusted") is False
            and oracle.get("deployment_authority") is False,
            "Fulcio parser escalated authority",
        ),
        (
            oracle.get("deployment_environment") == "",
            "certificate deployment environment is not authorized",
        ),
        (
            oracle.get("token_subject") == expected_subject,
            "certificate token subject mismatch",
        ),
    )
    claim_map = {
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
    for oracle_field, verified_field in claim_map.items():
        if oracle.get(oracle_field) != certificate.get(verified_field):
            raise ValueError(f"Fulcio claim disagreement: {oracle_field}")
    for passed, error in checks:
        if not passed:
            raise ValueError(error)

    return {
        "certificate_sha256": oracle["certificate_sha256"],
        "token_subject": oracle["token_subject"],
        "deployment_environment": oracle["deployment_environment"],
        "oracle": ORACLE,
        "dependency": DEPENDENCY,
        "dependency_version": DEPENDENCY_VERSION,
        "dependency_license": DEPENDENCY_LICENSE,
        "cryptographic_token_subject": True,
        "certificate_deployment_environment_absent": True,
        "deployment_authority": False,
        "production_trusted": False,
    }
