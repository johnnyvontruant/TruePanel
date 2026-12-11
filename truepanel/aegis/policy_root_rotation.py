"""Fail-closed policy-root rotation verification for AEGIS."""

from __future__ import annotations

import argparse
import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Final

from .independent_policy_witness import (
    DENIED_AUTHORITIES,
    _verify_signature,
    canonical,
    digest,
)

ROOT_SCHEMA: Final = "truepanel.aegis-policy-root/v1"
STATUS_REHEARSED: Final = "PYTHON_POLICY_ROOT_ROTATION_REHEARSED"
STATUS_HOLD: Final = "PYTHON_POLICY_ROOT_ROTATION_HOLD"


def build_root(
    *,
    version: int,
    active_key_sha256: str,
    policy_sha256: str,
    predecessor_sha256: str | None,
    revoked_key_sha256: list[str],
) -> dict[str, Any]:
    """Build one deterministic authority-free policy-root generation."""

    return {
        "schema": ROOT_SCHEMA,
        "scope": "aegis-recovery-policy",
        "version": version,
        "expires_at": "2027-06-01T00:00:00Z",
        "active_key_sha256": [active_key_sha256],
        "threshold": 1,
        "predecessor_sha256": predecessor_sha256,
        "revoked_key_sha256": revoked_key_sha256,
        "policy_sha256": policy_sha256,
        "denied_authorities": list(DENIED_AUTHORITIES),
    }


def _time(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00")).astimezone(UTC)


def evaluate_policy_root_rotation(
    *,
    policy: bytes,
    root_v1: dict[str, Any],
    root_v2: dict[str, Any],
    old_key_sha256: str,
    new_key_sha256: str,
    policy_signature_valid: bool,
    root_v1_signature_valid: bool,
    root_v2_old_signature_valid: bool,
    root_v2_new_signature_valid: bool,
    reference_time: str = "2026-12-10T12:00:00Z",
) -> dict[str, Any]:
    """Require contiguous dual-signed rotation and explicit old-key revocation."""

    errors: list[str] = []
    policy_sha256 = digest(policy)
    root_v1_sha256 = digest(canonical(root_v1))
    root_v2_sha256 = digest(canonical(root_v2))

    if not policy_signature_valid:
        errors.append("PolicySignatureInvalid")
    if not root_v1_signature_valid:
        errors.append("BootstrapRootSignatureInvalid")
    if not root_v2_old_signature_valid:
        errors.append("PredecessorThresholdUnsatisfied")
    if not root_v2_new_signature_valid:
        errors.append("SuccessorThresholdUnsatisfied")

    for root, expected_version in ((root_v1, 1), (root_v2, 2)):
        if root.get("schema") != ROOT_SCHEMA:
            errors.append("RootSchemaInvalid")
        if root.get("scope") != "aegis-recovery-policy":
            errors.append("RootScopeInvalid")
        if root.get("version") != expected_version:
            errors.append("RootVersionNonContiguous")
        if root.get("threshold") != 1:
            errors.append("RootThresholdInvalid")
        if root.get("policy_sha256") != policy_sha256:
            errors.append("PolicyDigestMismatch")
        if root.get("denied_authorities") != list(DENIED_AUTHORITIES):
            errors.append("AuthorityPolicyInvalid")
        try:
            if _time(root["expires_at"]) <= _time(reference_time):
                errors.append("RootExpired")
        except (KeyError, TypeError, ValueError):
            errors.append("RootExpiryInvalid")

    if root_v1.get("predecessor_sha256") is not None:
        errors.append("BootstrapPredecessorInvalid")
    if root_v2.get("predecessor_sha256") != root_v1_sha256:
        errors.append("PredecessorDigestMismatch")
    if root_v1.get("active_key_sha256") != [old_key_sha256]:
        errors.append("BootstrapKeySetInvalid")
    if root_v1.get("revoked_key_sha256") != []:
        errors.append("BootstrapRevocationInvalid")
    if root_v2.get("active_key_sha256") != [new_key_sha256]:
        errors.append("SuccessorKeySetInvalid")
    if root_v2.get("revoked_key_sha256") != [old_key_sha256]:
        errors.append("PredecessorRevocationMissing")
    if old_key_sha256 == new_key_sha256:
        errors.append("RootKeyReuse")
    if old_key_sha256 in root_v2.get("active_key_sha256", []):
        errors.append("RevokedKeyStillActive")

    errors = sorted(set(errors))
    return {
        "schema": "truepanel.aegis-python-policy-root-rotation-receipt/v1",
        "status": STATUS_HOLD if errors else STATUS_REHEARSED,
        "policy_sha256": policy_sha256,
        "root_v1_sha256": root_v1_sha256,
        "root_v2_sha256": root_v2_sha256,
        "versions": [1, 2],
        "active_key_sha256": [new_key_sha256],
        "revoked_key_sha256": [old_key_sha256],
        "signature_verifications": 4,
        "errors": errors,
        "production_trusted": False,
        "deployment_authority": False,
        "runtime_dependency": False,
        "network_calls": 0,
        "unsafe_acceptances": 0,
    }


def verify_policy_root_rotation(
    *,
    policy_path: Path,
    policy_signature_path: Path,
    root_v1_path: Path,
    root_v1_signature_path: Path,
    root_v2_path: Path,
    root_v2_old_signature_path: Path,
    root_v2_new_signature_path: Path,
    old_public_key_path: Path,
    new_public_key_path: Path,
    directory: Path,
) -> dict[str, Any]:
    """Cryptographically verify a public-only rotation package."""

    policy = policy_path.read_bytes().rstrip(b"\n")
    root_v1 = json.loads(root_v1_path.read_bytes())
    root_v2 = json.loads(root_v2_path.read_bytes())
    old_key_sha256 = hashlib.sha256(old_public_key_path.read_bytes()).hexdigest()
    new_key_sha256 = hashlib.sha256(new_public_key_path.read_bytes()).hexdigest()
    return evaluate_policy_root_rotation(
        policy=policy,
        root_v1=root_v1,
        root_v2=root_v2,
        old_key_sha256=old_key_sha256,
        new_key_sha256=new_key_sha256,
        policy_signature_valid=_verify_signature(
            old_public_key_path,
            policy,
            policy_signature_path.read_bytes(),
            directory,
            "rotation-policy",
        ),
        root_v1_signature_valid=_verify_signature(
            old_public_key_path,
            canonical(root_v1),
            root_v1_signature_path.read_bytes(),
            directory,
            "rotation-v1",
        ),
        root_v2_old_signature_valid=_verify_signature(
            old_public_key_path,
            canonical(root_v2),
            root_v2_old_signature_path.read_bytes(),
            directory,
            "rotation-v2-old",
        ),
        root_v2_new_signature_valid=_verify_signature(
            new_public_key_path,
            canonical(root_v2),
            root_v2_new_signature_path.read_bytes(),
            directory,
            "rotation-v2-new",
        ),
    )


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--bundle", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    bundle = args.bundle
    result = verify_policy_root_rotation(
        policy_path=bundle / "policy.json",
        policy_signature_path=bundle / "policy.sig",
        root_v1_path=bundle / "policy-root-v1.json",
        root_v1_signature_path=bundle / "policy-root-v1.sig",
        root_v2_path=bundle / "policy-root-v2.json",
        root_v2_old_signature_path=bundle / "policy-root-v2-old.sig",
        root_v2_new_signature_path=bundle / "policy-root-v2-new.sig",
        old_public_key_path=bundle / "policy-root-public.pem",
        new_public_key_path=bundle / "policy-root-v2-public.pem",
        directory=args.output.parent,
    )
    args.output.write_text(
        json.dumps(result, sort_keys=True, separators=(",", ":")) + "\n"
    )
    if result["status"] != STATUS_REHEARSED:
        raise SystemExit(f"policy root rotation held: {result['errors']}")


if __name__ == "__main__":
    main()
