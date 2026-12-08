"""Fail-closed consensus contract for an externally implemented DSSE oracle."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import Any, Final

from .portable_evidence_consensus import STATUS_CONSENSUS

STATUS_REHEARSED: Final = "EXTERNAL_DSSE_CONFORMANCE_REHEARSED"
STATUS_HOLD: Final = "EXTERNAL_DSSE_CONFORMANCE_HOLD"
EXTERNAL_ORACLE: Final = "go-securesystemslib-dsse"
EXTERNAL_DEPENDENCY: Final = "github.com/secure-systems-lab/go-securesystemslib"
EXTERNAL_VERSION: Final = "v0.11.1"


def evaluate_external_conformance(
    python_receipt: dict[str, Any],
    go_receipt: dict[str, Any],
    external_receipt: dict[str, Any],
    subject: bytes,
) -> dict[str, Any]:
    """Require exact agreement while keeping the external library replaceable."""

    digest = hashlib.sha256(subject).hexdigest()
    errors: list[str] = []
    identities = (
        (python_receipt, "python-openssl-dsse"),
        (go_receipt, "go-stdlib-dsse"),
        (external_receipt, EXTERNAL_ORACLE),
    )
    for receipt, identity in identities:
        if receipt.get("oracle") != identity:
            errors.append("OracleIdentityInvalid")
        if receipt.get("status") != STATUS_CONSENSUS:
            errors.append("OracleHeld")
        if receipt.get("subject_sha256") != digest:
            errors.append("SubjectConsensusFailure")
        if receipt.get("unsafe_acceptances") != 0:
            errors.append("UnsafeAcceptance")
        if (
            receipt.get("production_trusted") is not False
            or receipt.get("deployment_authority") is not False
        ):
            errors.append("AuthorityEscalation")

    if external_receipt.get("dependency") != EXTERNAL_DEPENDENCY:
        errors.append("ExternalDependencyInvalid")
    if external_receipt.get("dependency_version") != EXTERNAL_VERSION:
        errors.append("ExternalDependencyUnpinned")
    if external_receipt.get("dependency_license") != "MIT":
        errors.append("ExternalLicenseInvalid")
    if external_receipt.get("signature_verified") is not True:
        errors.append("ExternalSignatureUnverified")
    if external_receipt.get("positive_scenarios") != 1:
        errors.append("ExternalPositiveCoverageIncomplete")
    if external_receipt.get("negative_scenarios", 0) < 7:
        errors.append("ExternalNegativeCoverageIncomplete")
    if external_receipt.get("runtime_dependency") is not False:
        errors.append("RuntimeDependencyEscalation")
    if external_receipt.get("network_calls") != 0:
        errors.append("VerificationNetworkCall")

    errors = sorted(set(errors))
    return {
        "schema": "truepanel.aegis-external-dsse-conformance-receipt/v1",
        "status": STATUS_HOLD if errors else STATUS_REHEARSED,
        "subject_sha256": digest,
        "oracles": [identity for _, identity in identities],
        "external_dependency": f"{EXTERNAL_DEPENDENCY}@{EXTERNAL_VERSION}",
        "external_dependency_license": "MIT",
        "truepanel_policy_adapter": True,
        "errors": errors,
        "production_trusted": False,
        "deployment_authority": False,
        "runtime_dependency": False,
        "network_calls": 0,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--python-receipt", type=Path, required=True)
    parser.add_argument("--go-receipt", type=Path, required=True)
    parser.add_argument("--external-receipt", type=Path, required=True)
    parser.add_argument("--subject", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = evaluate_external_conformance(
        json.loads(args.python_receipt.read_bytes()),
        json.loads(args.go_receipt.read_bytes()),
        json.loads(args.external_receipt.read_bytes()),
        args.subject.read_bytes(),
    )
    args.output.write_text(
        json.dumps(result, sort_keys=True, separators=(",", ":")) + "\n"
    )


if __name__ == "__main__":
    main()
