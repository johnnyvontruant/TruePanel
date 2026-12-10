"""Fail-closed consensus for implementation-diverse policy witnesses."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import Any, Final

from .independent_policy_witness import STATUS_REHEARSED as PYTHON_REHEARSED

STATUS_REHEARSED: Final = "POLICY_WITNESS_DIVERSITY_REHEARSED"
STATUS_HOLD: Final = "POLICY_WITNESS_DIVERSITY_HOLD"
GO_STATUS_REHEARSED: Final = "GO_POLICY_WITNESS_REHEARSED"
PYTHON_ORACLE: Final = "python-openssl-policy-witness"
GO_ORACLE: Final = "go-stdlib-policy-witness"


def evaluate_policy_witness_consensus(
    python_receipt: dict[str, Any],
    go_receipt: dict[str, Any],
    subject: bytes,
) -> dict[str, Any]:
    """Require two policy implementations to agree on the exact evidence."""

    subject_digest = hashlib.sha256(subject).hexdigest()
    errors: list[str] = []
    if (
        python_receipt.get("schema")
        != "truepanel.aegis-independent-policy-witness-receipt/v1"
    ):
        errors.append("PythonReceiptSchemaInvalid")
    if python_receipt.get("status") != PYTHON_REHEARSED:
        errors.append("PythonPolicyWitnessHeld")
    if python_receipt.get("policy_signature_verified") is not True:
        errors.append("PythonPolicySignatureUnverified")
    if go_receipt.get("schema") != "truepanel.aegis-go-policy-witness-receipt/v1":
        errors.append("GoReceiptSchemaInvalid")
    if go_receipt.get("status") != GO_STATUS_REHEARSED:
        errors.append("GoPolicyWitnessHeld")
    if go_receipt.get("oracle") != GO_ORACLE:
        errors.append("GoOracleIdentityInvalid")
    if go_receipt.get("implementation") != "go-stdlib":
        errors.append("GoImplementationInvalid")
    if go_receipt.get("positive_scenarios") != 1:
        errors.append("PositiveCoverageIncomplete")
    if go_receipt.get("negative_scenarios", 0) < 7:
        errors.append("NegativeCoverageIncomplete")
    if go_receipt.get("signature_verifications") != 3:
        errors.append("SignatureCoverageIncomplete")

    for receipt in (python_receipt, go_receipt):
        if receipt.get("subject_sha256") != subject_digest:
            errors.append("SubjectConsensusFailure")
        if receipt.get("unsafe_acceptances") != 0:
            errors.append("UnsafeAcceptance")
        if (
            receipt.get("production_trusted") is not False
            or receipt.get("deployment_authority") is not False
        ):
            errors.append("AuthorityEscalation")
        if receipt.get("runtime_dependency") is not False:
            errors.append("RuntimeDependencyEscalation")
        if receipt.get("network_calls") != 0:
            errors.append("VerificationNetworkCall")

    for name in ("evidence_sha256", "policy_sha256"):
        if not python_receipt.get(name) or python_receipt.get(name) != go_receipt.get(
            name
        ):
            errors.append(f"{name.removesuffix('_sha256').title()}ConsensusFailure")

    if python_receipt.get("witnesses") != ["witness-alpha", "witness-bravo"]:
        errors.append("PythonWitnessSetInvalid")
    if go_receipt.get("witnesses") != ["witness-alpha", "witness-bravo"]:
        errors.append("GoWitnessSetInvalid")
    if python_receipt.get("witness_threshold") != 2:
        errors.append("PythonWitnessThresholdInvalid")
    if go_receipt.get("witness_threshold") != 2:
        errors.append("GoWitnessThresholdInvalid")

    errors = sorted(set(errors))
    return {
        "schema": "truepanel.aegis-policy-witness-consensus-receipt/v1",
        "status": STATUS_HOLD if errors else STATUS_REHEARSED,
        "subject_sha256": subject_digest,
        "evidence_sha256": python_receipt.get("evidence_sha256"),
        "policy_sha256": python_receipt.get("policy_sha256"),
        "oracles": [PYTHON_ORACLE, GO_ORACLE],
        "implementation_diverse": True,
        "witnesses": ["witness-alpha", "witness-bravo"],
        "witness_threshold": 2,
        "errors": errors,
        "production_trusted": False,
        "deployment_authority": False,
        "runtime_dependency": False,
        "network_calls": 0,
        "unsafe_acceptances": 0,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--python-receipt", type=Path, required=True)
    parser.add_argument("--go-receipt", type=Path, required=True)
    parser.add_argument("--subject", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = evaluate_policy_witness_consensus(
        json.loads(args.python_receipt.read_bytes()),
        json.loads(args.go_receipt.read_bytes()),
        args.subject.read_bytes(),
    )
    args.output.write_text(
        json.dumps(result, sort_keys=True, separators=(",", ":")) + "\n"
    )
    if result["status"] != STATUS_REHEARSED:
        raise SystemExit(f"policy witness consensus held: {result['errors']}")


if __name__ == "__main__":
    main()
