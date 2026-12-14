"""Digest-bound execution receipts for isolated policy-root quorum runners."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from pathlib import Path
from typing import Any, Final

SCHEMA: Final = "truepanel.aegis-quorum-runner-receipt/v1"
SOURCE_SHA = re.compile(r"^[0-9a-f]{40}$")
ROLES: Final = {
    "policy-root-quorum-python-runner": ("python-openssl", "Linux"),
    "policy-root-quorum-go-runner": ("go-stdlib", "macOS"),
}


def canonical_digest(value: dict[str, Any]) -> str:
    """Return the digest of the canonical JSON representation."""

    payload = json.dumps(value, sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(payload).hexdigest()


def bundle_digest(bundle: Path) -> str:
    """Bind every public bundle path and byte without following symlinks."""

    digest = hashlib.sha256()
    files = sorted(path for path in bundle.rglob("*") if path.is_file())
    if not files:
        raise ValueError("public quorum bundle is empty")
    for path in files:
        if path.is_symlink():
            raise ValueError("public quorum bundle contains a symlink")
        relative = path.relative_to(bundle).as_posix().encode()
        data = path.read_bytes()
        digest.update(len(relative).to_bytes(4, "big"))
        digest.update(relative)
        digest.update(len(data).to_bytes(8, "big"))
        digest.update(data)
    return digest.hexdigest()


def build_quorum_runner_receipt(
    verifier_receipt: dict[str, Any],
    *,
    runner_job: str,
    runner_os: str,
    workflow_run_id: int,
    workflow_run_attempt: int,
    source_sha: str,
    public_bundle_sha256: str,
) -> dict[str, Any]:
    """Describe one verifier result without granting identity or authority."""

    expected = ROLES.get(runner_job)
    if expected is None:
        raise ValueError("runner job is outside the reviewed two-job contract")
    implementation, expected_os = expected
    if runner_os != expected_os:
        raise ValueError("runner OS does not match the reviewed job contract")
    if not SOURCE_SHA.fullmatch(source_sha):
        raise ValueError("source SHA must be lowercase full-length Git SHA-1")
    if workflow_run_id <= 0 or workflow_run_attempt <= 0:
        raise ValueError("workflow identity must be positive")
    if not re.fullmatch(r"[0-9a-f]{64}", public_bundle_sha256):
        raise ValueError("bundle digest must be lowercase SHA-256")

    return {
        "schema": SCHEMA,
        "runner_job": runner_job,
        "runner_os": runner_os,
        "implementation": implementation,
        "workflow_run_id": workflow_run_id,
        "workflow_run_attempt": workflow_run_attempt,
        "source_sha": source_sha,
        "public_bundle_sha256": public_bundle_sha256,
        "verifier_receipt_sha256": canonical_digest(verifier_receipt),
        "verifier_status": verifier_receipt.get("status"),
        "ceremony_sha256": verifier_receipt.get("ceremony_sha256"),
        "root_v2_sha256": verifier_receipt.get("root_v2_sha256"),
        "github_hosted": True,
        "fresh_runner_claimed": True,
        "separately_operated": False,
        "artifact_attested": False,
        "secrets_consumed": False,
        "verifier_network_calls": verifier_receipt.get("network_calls"),
        "production_trusted": False,
        "deployment_authority": False,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--verifier-receipt", type=Path, required=True)
    parser.add_argument("--bundle", type=Path, required=True)
    parser.add_argument("--runner-job", required=True)
    parser.add_argument("--runner-os", required=True)
    parser.add_argument("--workflow-run-id", type=int, required=True)
    parser.add_argument("--workflow-run-attempt", type=int, required=True)
    parser.add_argument("--source-sha", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    verifier_receipt = json.loads(args.verifier_receipt.read_bytes())
    result = build_quorum_runner_receipt(
        verifier_receipt,
        runner_job=args.runner_job,
        runner_os=args.runner_os,
        workflow_run_id=args.workflow_run_id,
        workflow_run_attempt=args.workflow_run_attempt,
        source_sha=args.source_sha,
        public_bundle_sha256=bundle_digest(args.bundle),
    )
    args.output.write_text(
        json.dumps(result, sort_keys=True, separators=(",", ":")) + "\n"
    )


if __name__ == "__main__":
    main()
