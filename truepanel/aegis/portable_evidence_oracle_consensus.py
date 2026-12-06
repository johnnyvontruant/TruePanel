"""Consensus contract for two portable-evidence policy implementations."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

from .portable_evidence_consensus import STATUS_CONSENSUS, STATUS_HOLD


def evaluate_oracle_consensus(
    python_receipt: dict[str, Any], go_receipt: dict[str, Any], subject: bytes
) -> dict[str, Any]:
    digest = hashlib.sha256(subject).hexdigest()
    errors: list[str] = []
    if python_receipt.get("oracle") != "python-openssl-dsse":
        errors.append("PythonOracleIdentityInvalid")
    if go_receipt.get("oracle") != "go-stdlib-dsse":
        errors.append("GoOracleIdentityInvalid")
    for receipt in (python_receipt, go_receipt):
        if receipt.get("status") != STATUS_CONSENSUS:
            errors.append("OracleHeld")
        if receipt.get("subject_sha256") != digest:
            errors.append("SubjectConsensusFailure")
        if (
            receipt.get("production_trusted") is not False
            or receipt.get("deployment_authority") is not False
        ):
            errors.append("AuthorityEscalation")
        if receipt.get("unsafe_acceptances") != 0:
            errors.append("UnsafeAcceptance")
    errors = sorted(set(errors))
    return {
        "schema": "truepanel.aegis-portable-evidence-consensus-receipt/v1",
        "status": STATUS_HOLD if errors else STATUS_CONSENSUS,
        "subject_sha256": digest,
        "oracles": ["go-stdlib-dsse", "python-openssl-dsse"],
        "implementation_diverse": True,
        "errors": errors,
        "production_trusted": False,
        "deployment_authority": False,
        "network_calls": 0,
    }


def main() -> None:
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("--python-receipt", type=Path, required=True)
    parser.add_argument("--go-receipt", type=Path, required=True)
    parser.add_argument("--subject", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = evaluate_oracle_consensus(
        json.loads(args.python_receipt.read_bytes()),
        json.loads(args.go_receipt.read_bytes()),
        args.subject.read_bytes(),
    )
    args.output.write_text(
        json.dumps(result, sort_keys=True, separators=(",", ":")) + "\n"
    )


if __name__ == "__main__":
    main()
