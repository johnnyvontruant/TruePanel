"""Consensus gate for implementation-diverse policy-root quorum verification."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any, Final

from .policy_root_quorum import STATUS_REHEARSED as PYTHON_REHEARSED

STATUS_REHEARSED: Final = "POLICY_ROOT_QUORUM_CONSENSUS_REHEARSED"
STATUS_HOLD: Final = "POLICY_ROOT_QUORUM_CONSENSUS_HOLD"
GO_REHEARSED: Final = "GO_POLICY_ROOT_QUORUM_REHEARSED"
GO_ORACLE: Final = "go-stdlib-policy-root-quorum"


def evaluate_policy_root_quorum_consensus(
    python_receipt: dict[str, Any],
    go_receipt: dict[str, Any],
) -> dict[str, Any]:
    """Require independent implementations to agree on the exact quorum."""

    errors: list[str] = []
    if python_receipt.get("schema") != "truepanel.aegis-policy-root-quorum-receipt/v1":
        errors.append("PythonReceiptSchemaInvalid")
    if python_receipt.get("status") != PYTHON_REHEARSED:
        errors.append("PythonQuorumHeld")
    if go_receipt.get("schema") != "truepanel.aegis-go-policy-root-quorum-receipt/v1":
        errors.append("GoReceiptSchemaInvalid")
    if go_receipt.get("status") != GO_REHEARSED:
        errors.append("GoQuorumHeld")
    if go_receipt.get("oracle") != GO_ORACLE:
        errors.append("GoOracleIdentityInvalid")
    if go_receipt.get("implementation") != "go-stdlib":
        errors.append("GoImplementationInvalid")
    if go_receipt.get("positive_scenarios") != 1:
        errors.append("PositiveCoverageIncomplete")
    if go_receipt.get("negative_scenarios", 0) < 12:
        errors.append("NegativeCoverageIncomplete")
    if len(go_receipt.get("held_faults", [])) < 12:
        errors.append("HeldFaultCorpusIncomplete")
    if go_receipt.get("signature_verifications") != 3:
        errors.append("SignatureCoverageIncomplete")

    for receipt in (python_receipt, go_receipt):
        if receipt.get("authorized_signers") != 5:
            errors.append("SignerRosterConsensusFailure")
        if receipt.get("threshold") != 3:
            errors.append("ThresholdConsensusFailure")
        if receipt.get("valid_unique_signers") != 3:
            errors.append("ValidSignerConsensusFailure")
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

    for name in ("ceremony_sha256", "root_v2_sha256"):
        if not python_receipt.get(name) or python_receipt.get(name) != go_receipt.get(
            name
        ):
            errors.append(f"{name.removesuffix('_sha256').title()}ConsensusFailure")

    errors = sorted(set(errors))
    return {
        "schema": "truepanel.aegis-policy-root-quorum-consensus-receipt/v1",
        "status": STATUS_HOLD if errors else STATUS_REHEARSED,
        "ceremony_sha256": python_receipt.get("ceremony_sha256"),
        "root_v2_sha256": python_receipt.get("root_v2_sha256"),
        "oracles": ["python-openssl-policy-root-quorum", GO_ORACLE],
        "implementation_diverse": True,
        "authorized_signers": 5,
        "threshold": 3,
        "valid_unique_signers": 3,
        "separately_operated_custodians": 0,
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
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = evaluate_policy_root_quorum_consensus(
        json.loads(args.python_receipt.read_bytes()),
        json.loads(args.go_receipt.read_bytes()),
    )
    args.output.write_text(
        json.dumps(result, sort_keys=True, separators=(",", ":")) + "\n"
    )
    if result["status"] != STATUS_REHEARSED:
        raise SystemExit(f"policy root quorum consensus held: {result['errors']}")


if __name__ == "__main__":
    main()
