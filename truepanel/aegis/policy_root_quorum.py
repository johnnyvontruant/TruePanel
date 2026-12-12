"""Fail-closed approval quorum for an AEGIS policy-root ceremony."""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Final

from .independent_policy_witness import DENIED_AUTHORITIES, _verify_signature, canonical

SCHEMA: Final = "truepanel.aegis-policy-root-quorum/v1"
STATUS_REHEARSED: Final = "POLICY_ROOT_QUORUM_REHEARSED"
STATUS_HOLD: Final = "POLICY_ROOT_QUORUM_HOLD"
REQUIRED_SIGNERS: Final = 5
THRESHOLD: Final = 3


def build_manifest(root_v2: bytes, signer_digests: list[str]) -> dict[str, Any]:
    """Build one authority-free, digest-bound ceremony proposal."""

    return {
        "schema": SCHEMA,
        "ceremony_id": "aegis-policy-root-v2-approval",
        "generation": 1,
        "root_v2_sha256": hashlib.sha256(root_v2).hexdigest(),
        "authorized_signer_sha256": sorted(signer_digests),
        "threshold": THRESHOLD,
        "expires_at": "2027-06-01T00:00:00Z",
        "denied_authorities": list(DENIED_AUTHORITIES),
    }


def evaluate_policy_root_quorum(
    *,
    manifest: dict[str, Any],
    root_v2: bytes,
    signatures: list[dict[str, Any]],
    predecessor_status: str,
    reference_time: str = "2026-12-11T12:00:00Z",
) -> dict[str, Any]:
    """Require three unique authorized valid approvals over one exact root."""

    errors: list[str] = []
    authorized = manifest.get("authorized_signer_sha256", [])
    if predecessor_status != "POLICY_ROOT_ROTATION_REHEARSED":
        errors.append("PredecessorRotationHeld")
    if manifest.get("schema") != SCHEMA:
        errors.append("ManifestSchemaInvalid")
    if manifest.get("ceremony_id") != "aegis-policy-root-v2-approval":
        errors.append("CeremonyIdentityInvalid")
    if manifest.get("generation") != 1:
        errors.append("CeremonyGenerationInvalid")
    if manifest.get("root_v2_sha256") != hashlib.sha256(root_v2).hexdigest():
        errors.append("RootDigestMismatch")
    if not isinstance(authorized, list) or len(authorized) != REQUIRED_SIGNERS:
        errors.append("SignerRosterInvalid")
        authorized = []
    if authorized != sorted(set(authorized)):
        errors.append("SignerRosterNotUnique")
    if manifest.get("threshold") != THRESHOLD:
        errors.append("ThresholdPolicyInvalid")
    if manifest.get("denied_authorities") != list(DENIED_AUTHORITIES):
        errors.append("AuthorityPolicyInvalid")
    try:
        expiry = datetime.fromisoformat(manifest["expires_at"].replace("Z", "+00:00"))
        now = datetime.fromisoformat(reference_time.replace("Z", "+00:00"))
        if expiry.astimezone(UTC) <= now.astimezone(UTC):
            errors.append("CeremonyExpired")
    except (KeyError, TypeError, ValueError):
        errors.append("CeremonyExpiryInvalid")

    seen: set[str] = set()
    valid: set[str] = set()
    for signature in signatures:
        signer = signature.get("signer_sha256")
        if not isinstance(signer, str) or signer not in authorized:
            errors.append("UnauthorizedSigner")
            continue
        if signer in seen:
            errors.append("DuplicateSigner")
            continue
        seen.add(signer)
        if signature.get("valid") is True:
            valid.add(signer)
        else:
            errors.append("SignatureInvalid")
    if len(valid) < THRESHOLD:
        errors.append("QuorumUnsatisfied")

    errors = sorted(set(errors))
    return {
        "schema": "truepanel.aegis-policy-root-quorum-receipt/v1",
        "status": STATUS_HOLD if errors else STATUS_REHEARSED,
        "ceremony_sha256": hashlib.sha256(canonical(manifest)).hexdigest(),
        "root_v2_sha256": hashlib.sha256(root_v2).hexdigest(),
        "authorized_signers": len(authorized),
        "threshold": THRESHOLD,
        "valid_unique_signers": len(valid),
        "errors": errors,
        "production_trusted": False,
        "deployment_authority": False,
        "runtime_dependency": False,
        "network_calls": 0,
        "unsafe_acceptances": 0,
    }


def verify_policy_root_quorum(bundle: Path, predecessor_status: str) -> dict[str, Any]:
    """Verify a public-only OpenSSL ceremony bundle."""

    manifest = json.loads((bundle / "ceremony.json").read_bytes())
    root_v2 = (bundle / "policy-root-v2.json").read_bytes().rstrip(b"\n")
    approvals = json.loads((bundle / "approvals.json").read_bytes())
    signatures: list[dict[str, Any]] = []
    for approval in approvals:
        identity = approval["identity"]
        public_key = bundle / f"{identity}-public.pem"
        key_digest = hashlib.sha256(public_key.read_bytes()).hexdigest()
        signature = base64.b64decode(approval["signature"], validate=True)
        signature_path = bundle / f"{identity}.sig"
        signature_path.write_bytes(signature)
        valid = _verify_signature(
            public_key,
            canonical(manifest),
            signature,
            bundle,
            f"quorum-{identity}",
        )
        signature_path.unlink()
        signatures.append({"signer_sha256": key_digest, "valid": valid})
    return evaluate_policy_root_quorum(
        manifest=manifest,
        root_v2=root_v2,
        signatures=signatures,
        predecessor_status=predecessor_status,
    )


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--bundle", type=Path, required=True)
    parser.add_argument("--predecessor-receipt", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    predecessor = json.loads(args.predecessor_receipt.read_bytes())
    result = verify_policy_root_quorum(args.bundle, predecessor.get("status", ""))
    args.output.write_text(
        json.dumps(result, sort_keys=True, separators=(",", ":")) + "\n"
    )
    if result["status"] != STATUS_REHEARSED:
        raise SystemExit(f"policy root quorum held: {result['errors']}")


if __name__ == "__main__":
    main()
