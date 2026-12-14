"""Consensus gate for digest-bound quorum receipts from isolated runners."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any, Final

from .policy_root_quorum_consensus import (
    STATUS_REHEARSED as QUORUM_CONSENSUS_REHEARSED,
)
from .policy_root_quorum_consensus import evaluate_policy_root_quorum_consensus
from .quorum_runner_receipt import ROLES, SCHEMA, canonical_digest

STATUS_REHEARSED: Final = "CROSS_RUNNER_QUORUM_CONSENSUS_REHEARSED"
STATUS_HOLD: Final = "CROSS_RUNNER_QUORUM_CONSENSUS_HOLD"


def evaluate_cross_runner_quorum_consensus(
    python_receipt: dict[str, Any],
    go_receipt: dict[str, Any],
    python_runner: dict[str, Any],
    go_runner: dict[str, Any],
) -> dict[str, Any]:
    """Require content and execution-bound agreement across two fresh jobs."""

    base = evaluate_policy_root_quorum_consensus(python_receipt, go_receipt)
    errors = (
        []
        if base["status"] == QUORUM_CONSENSUS_REHEARSED
        else ["ImplementationConsensusHeld"]
    )
    pairs = (
        (
            python_runner,
            python_receipt,
            "policy-root-quorum-python-runner",
            "python-openssl",
            "Linux",
            "Python",
        ),
        (
            go_runner,
            go_receipt,
            "policy-root-quorum-go-runner",
            "go-stdlib",
            "macOS",
            "Go",
        ),
    )
    for runner, receipt, job, implementation, runner_os, label in pairs:
        if runner.get("schema") != SCHEMA:
            errors.append(f"{label}RunnerSchemaInvalid")
        if runner.get("runner_job") != job:
            errors.append(f"{label}RunnerJobInvalid")
        if runner.get("implementation") != implementation:
            errors.append(f"{label}RunnerImplementationInvalid")
        if runner.get("runner_os") != runner_os:
            errors.append(f"{label}RunnerOSInvalid")
        if runner.get("verifier_receipt_sha256") != canonical_digest(receipt):
            errors.append(f"{label}ReceiptDigestMismatch")
        if runner.get("verifier_status") != receipt.get("status"):
            errors.append(f"{label}StatusBindingMismatch")
        for name in ("ceremony_sha256", "root_v2_sha256"):
            if runner.get(name) != receipt.get(name):
                errors.append(f"{label}{name.title()}BindingMismatch")
        if runner.get("github_hosted") is not True:
            errors.append(f"{label}HostedRunnerUnproven")
        if runner.get("fresh_runner_claimed") is not True:
            errors.append(f"{label}FreshRunnerUnproven")
        if runner.get("separately_operated") is not False:
            errors.append(f"{label}OperatorClaimUnsupported")
        if runner.get("secrets_consumed") is not False:
            errors.append(f"{label}SecretConsumptionDetected")
        if runner.get("verifier_network_calls") != 0:
            errors.append(f"{label}VerifierNetworkCall")
        if (
            runner.get("production_trusted") is not False
            or runner.get("deployment_authority") is not False
        ):
            errors.append(f"{label}AuthorityEscalation")

    if python_runner.get("runner_job") == go_runner.get("runner_job"):
        errors.append("RunnerJobNotDistinct")
    if python_runner.get("runner_os") == go_runner.get("runner_os"):
        errors.append("RunnerOSNotDistinct")
    for name, error in (
        ("workflow_run_id", "WorkflowRunMismatch"),
        ("workflow_run_attempt", "WorkflowAttemptMismatch"),
        ("source_sha", "SourceRevisionMismatch"),
        ("public_bundle_sha256", "PublicBundleMismatch"),
    ):
        if not python_runner.get(name) or python_runner.get(name) != go_runner.get(
            name
        ):
            errors.append(error)

    errors = sorted(set(errors))
    return {
        "schema": "truepanel.aegis-cross-runner-quorum-consensus-receipt/v1",
        "status": STATUS_HOLD if errors else STATUS_REHEARSED,
        "workflow_run_id": python_runner.get("workflow_run_id"),
        "workflow_run_attempt": python_runner.get("workflow_run_attempt"),
        "source_sha": python_runner.get("source_sha"),
        "public_bundle_sha256": python_runner.get("public_bundle_sha256"),
        "ceremony_sha256": base.get("ceremony_sha256"),
        "root_v2_sha256": base.get("root_v2_sha256"),
        "runner_jobs": sorted(ROLES),
        "runner_operating_systems": ["Linux", "macOS"],
        "distinct_runner_jobs": 2,
        "distinct_runner_operating_systems": 2,
        "fresh_hosted_runners_claimed": 2,
        "separately_operated_verifier_organizations": 0,
        "artifact_attestations": 0,
        "errors": errors,
        "production_trusted": False,
        "deployment_authority": False,
        "runtime_dependency": False,
        "verification_network_calls": 0,
        "unsafe_acceptances": 0,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--python-receipt", type=Path, required=True)
    parser.add_argument("--go-receipt", type=Path, required=True)
    parser.add_argument("--python-runner-receipt", type=Path, required=True)
    parser.add_argument("--go-runner-receipt", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = evaluate_cross_runner_quorum_consensus(
        json.loads(args.python_receipt.read_bytes()),
        json.loads(args.go_receipt.read_bytes()),
        json.loads(args.python_runner_receipt.read_bytes()),
        json.loads(args.go_runner_receipt.read_bytes()),
    )
    args.output.write_text(
        json.dumps(result, sort_keys=True, separators=(",", ":")) + "\n"
    )
    if result["status"] != STATUS_REHEARSED:
        raise SystemExit(f"cross-runner quorum consensus held: {result['errors']}")


if __name__ == "__main__":
    main()
