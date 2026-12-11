"""Consensus gate for implementation-diverse policy-root rotation."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any, Final

from .policy_root_rotation import STATUS_REHEARSED as PYTHON_REHEARSED
from .policy_witness_consensus import STATUS_REHEARSED as PREDECESSOR_REHEARSED

STATUS_REHEARSED: Final = "POLICY_ROOT_ROTATION_REHEARSED"
STATUS_HOLD: Final = "POLICY_ROOT_ROTATION_HOLD"
GO_REHEARSED: Final = "GO_POLICY_ROOT_ROTATION_REHEARSED"


def evaluate_policy_root_rotation_consensus(
    python_receipt: dict[str, Any],
    go_receipt: dict[str, Any],
    predecessor_receipt: dict[str, Any],
) -> dict[str, Any]:
    """Require two implementations and the predecessor policy receipt to agree."""

    errors: list[str] = []
    if (
        python_receipt.get("schema")
        != "truepanel.aegis-python-policy-root-rotation-receipt/v1"
    ):
        errors.append("PythonReceiptSchemaInvalid")
    if go_receipt.get("schema") != "truepanel.aegis-go-policy-root-rotation-receipt/v1":
        errors.append("GoReceiptSchemaInvalid")
    if predecessor_receipt.get("status") != PREDECESSOR_REHEARSED:
        errors.append("PredecessorPolicyConsensusHeld")
    if python_receipt.get("status") != PYTHON_REHEARSED:
        errors.append("PythonRootRotationHeld")
    if go_receipt.get("status") != GO_REHEARSED:
        errors.append("GoRootRotationHeld")
    if go_receipt.get("oracle") != "go-stdlib-policy-root-rotation":
        errors.append("GoOracleIdentityInvalid")
    if go_receipt.get("implementation") != "go-stdlib":
        errors.append("GoImplementationInvalid")
    if go_receipt.get("signature_verifications") != 4:
        errors.append("SignatureCoverageIncomplete")
    if go_receipt.get("negative_scenarios", 0) < 8:
        errors.append("NegativeCoverageIncomplete")

    for receipt in (python_receipt, go_receipt):
        if receipt.get("policy_sha256") != predecessor_receipt.get("policy_sha256"):
            errors.append("PolicyContinuityFailure")
        if receipt.get("versions") != [1, 2]:
            errors.append("VersionContinuityFailure")
        if receipt.get("unsafe_acceptances") != 0:
            errors.append("UnsafeAcceptance")
        if receipt.get("network_calls") != 0:
            errors.append("VerificationNetworkCall")
        if receipt.get("runtime_dependency") is not False:
            errors.append("RuntimeDependencyEscalation")
        if (
            receipt.get("production_trusted") is not False
            or receipt.get("deployment_authority") is not False
        ):
            errors.append("AuthorityEscalation")

    for name in (
        "policy_sha256",
        "root_v1_sha256",
        "root_v2_sha256",
        "active_key_sha256",
        "revoked_key_sha256",
    ):
        if not python_receipt.get(name) or python_receipt.get(name) != go_receipt.get(
            name
        ):
            errors.append(f"{name.removesuffix('_sha256').title()}ConsensusFailure")

    errors = sorted(set(errors))
    return {
        "schema": "truepanel.aegis-policy-root-rotation-consensus/v1",
        "status": STATUS_HOLD if errors else STATUS_REHEARSED,
        "policy_sha256": python_receipt.get("policy_sha256"),
        "root_v1_sha256": python_receipt.get("root_v1_sha256"),
        "root_v2_sha256": python_receipt.get("root_v2_sha256"),
        "versions": [1, 2],
        "active_key_sha256": python_receipt.get("active_key_sha256"),
        "revoked_key_sha256": python_receipt.get("revoked_key_sha256"),
        "oracles": [
            "python-openssl-policy-root-rotation",
            "go-stdlib-policy-root-rotation",
        ],
        "implementation_diverse": True,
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
    parser.add_argument("--predecessor-receipt", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = evaluate_policy_root_rotation_consensus(
        json.loads(args.python_receipt.read_bytes()),
        json.loads(args.go_receipt.read_bytes()),
        json.loads(args.predecessor_receipt.read_bytes()),
    )
    args.output.write_text(
        json.dumps(result, sort_keys=True, separators=(",", ":")) + "\n"
    )
    if result["status"] != STATUS_REHEARSED:
        raise SystemExit(f"policy root rotation consensus held: {result['errors']}")


if __name__ == "__main__":
    main()
