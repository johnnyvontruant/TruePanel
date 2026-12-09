"""Offline signed-policy and independent-witness quorum for AEGIS evidence."""

from __future__ import annotations

import base64
import hashlib
import json
import subprocess
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Final

from .external_dsse_conformance import STATUS_REHEARSED as EXTERNAL_REHEARSED

STATUS_REHEARSED: Final = "INDEPENDENT_POLICY_WITNESS_REHEARSED"
STATUS_HOLD: Final = "INDEPENDENT_POLICY_WITNESS_HOLD"
POLICY_SCHEMA: Final = "truepanel.aegis-independent-policy/v1"
DECISION_SCHEMA: Final = "truepanel.aegis-independent-policy-decision/v1"
REQUIRED_ORACLES: Final = (
    "python-openssl-dsse",
    "go-stdlib-dsse",
    "go-securesystemslib-dsse",
)
REQUIRED_WITNESSES: Final = ("witness-alpha", "witness-bravo")
DENIED_AUTHORITIES: Final = (
    "production_trusted",
    "deployment_authority",
    "runtime_authority",
    "network_mutation_authority",
    "storage_authority",
    "hardware_authority",
)


def canonical(value: Any) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":")).encode()


def digest(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def _time(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00")).astimezone(UTC)


def build_policy(subject: bytes, external_receipt: dict[str, Any]) -> dict[str, Any]:
    return {
        "schema": POLICY_SCHEMA,
        "version": 1,
        "expires_at": "2027-01-01T00:00:00Z",
        "subject_sha256": digest(subject),
        "evidence_sha256": digest(canonical(external_receipt)),
        "required_evidence_status": EXTERNAL_REHEARSED,
        "steps": [
            {
                "name": "external-dsse-conformance",
                "required_oracles": list(REQUIRED_ORACLES),
                "required_witnesses": list(REQUIRED_WITNESSES),
                "threshold": 2,
            }
        ],
        "denied_authorities": list(DENIED_AUTHORITIES),
    }


def decision_payload(decision: dict[str, Any]) -> bytes:
    return canonical(
        {key: value for key, value in decision.items() if key != "signature"}
    )


def _verify_signature(
    public_key: Path, message: bytes, signature: bytes, directory: Path, stem: str
) -> bool:
    message_path = directory / f"{stem}.message"
    signature_path = directory / f"{stem}.signature"
    message_path.write_bytes(message)
    signature_path.write_bytes(signature)
    result = subprocess.run(
        [
            "openssl",
            "pkeyutl",
            "-verify",
            "-pubin",
            "-inkey",
            str(public_key),
            "-rawin",
            "-in",
            str(message_path),
            "-sigfile",
            str(signature_path),
        ],
        check=False,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    message_path.unlink(missing_ok=True)
    signature_path.unlink(missing_ok=True)
    return result.returncode == 0


def evaluate_policy_witness(
    *,
    subject: bytes,
    external_receipt: dict[str, Any],
    policy: dict[str, Any],
    policy_signature_valid: bool,
    decisions: list[dict[str, Any]],
    signature_results: dict[str, bool],
    key_digests: dict[str, str],
    reference_time: str = "2026-12-08T12:00:00Z",
) -> dict[str, Any]:
    """Apply the exact TruePanel policy after cryptographic verification."""

    errors: list[str] = []
    subject_digest = digest(subject)
    evidence_digest = digest(canonical(external_receipt))
    policy_digest = digest(canonical(policy))
    if not policy_signature_valid:
        errors.append("PolicySignatureInvalid")
    if policy.get("schema") != POLICY_SCHEMA or policy.get("version") != 1:
        errors.append("PolicyVersionInvalid")
    if policy.get("subject_sha256") != subject_digest:
        errors.append("PolicySubjectMismatch")
    if policy.get("evidence_sha256") != evidence_digest:
        errors.append("PolicyEvidenceMismatch")
    try:
        if _time(policy["expires_at"]) <= _time(reference_time):
            errors.append("PolicyExpired")
    except (KeyError, TypeError, ValueError):
        errors.append("PolicyExpiryInvalid")

    steps = policy.get("steps")
    if not isinstance(steps, list) or len(steps) != 1:
        errors.append("PolicyStepCardinalityInvalid")
        step: dict[str, Any] = {}
    else:
        step = steps[0] if isinstance(steps[0], dict) else {}
    if step.get("name") != "external-dsse-conformance":
        errors.append("PolicyStepInvalid")
    if step.get("required_oracles") != list(REQUIRED_ORACLES):
        errors.append("RequiredOraclesInvalid")
    if step.get("required_witnesses") != list(REQUIRED_WITNESSES):
        errors.append("RequiredWitnessesInvalid")
    if step.get("threshold") != 2:
        errors.append("WitnessThresholdInvalid")
    if policy.get("denied_authorities") != list(DENIED_AUTHORITIES):
        errors.append("AuthorityPolicyInvalid")

    if external_receipt.get("status") != EXTERNAL_REHEARSED:
        errors.append("PredecessorHeld")
    if external_receipt.get("subject_sha256") != subject_digest:
        errors.append("PredecessorSubjectMismatch")
    if external_receipt.get("oracles") != list(REQUIRED_ORACLES):
        errors.append("PredecessorOracleSetInvalid")
    if any(external_receipt.get(name) is not False for name in DENIED_AUTHORITIES[:2]):
        errors.append("AuthorityEscalation")

    identities = [item.get("witness_id") for item in decisions]
    if len(decisions) != 2 or sorted(identities) != sorted(REQUIRED_WITNESSES):
        errors.append("WitnessQuorumIncomplete")
    if len(set(identities)) != len(identities):
        errors.append("DuplicateWitnessIdentity")
    used_keys = [key_digests.get(str(identity), "") for identity in identities]
    if not all(used_keys) or len(set(used_keys)) != len(used_keys):
        errors.append("WitnessKeySeparationInvalid")

    for decision in decisions:
        identity = str(decision.get("witness_id", ""))
        if decision.get("schema") != DECISION_SCHEMA:
            errors.append("WitnessDecisionSchemaInvalid")
        if decision.get("policy_sha256") != policy_digest:
            errors.append("WitnessPolicyMismatch")
        if decision.get("evidence_sha256") != evidence_digest:
            errors.append("WitnessEvidenceMismatch")
        if decision.get("subject_sha256") != subject_digest:
            errors.append("WitnessSubjectMismatch")
        if decision.get("decision") != "POLICY_SATISFIED":
            errors.append("WitnessDecisionHeld")
        if decision.get("epoch") != 1:
            errors.append("WitnessEpochInvalid")
        if signature_results.get(identity) is not True:
            errors.append("WitnessSignatureInvalid")
        if any(decision.get(name) is not False for name in DENIED_AUTHORITIES):
            errors.append("AuthorityEscalation")

    errors = sorted(set(errors))
    return {
        "schema": "truepanel.aegis-independent-policy-witness-receipt/v1",
        "status": STATUS_HOLD if errors else STATUS_REHEARSED,
        "subject_sha256": subject_digest,
        "evidence_sha256": evidence_digest,
        "policy_sha256": policy_digest,
        "policy_signature_verified": policy_signature_valid,
        "witnesses": sorted(set(str(value) for value in identities if value)),
        "witness_threshold": 2,
        "errors": errors,
        "production_trusted": False,
        "deployment_authority": False,
        "runtime_dependency": False,
        "network_calls": 0,
        "unsafe_acceptances": 0,
    }


def verify_policy_bundle(
    *,
    subject: bytes,
    external_receipt: dict[str, Any],
    policy: dict[str, Any],
    policy_signature: bytes,
    policy_public_key: Path,
    decisions: list[dict[str, Any]],
    witness_public_keys: dict[str, Path],
    directory: Path,
) -> dict[str, Any]:
    policy_valid = _verify_signature(
        policy_public_key, canonical(policy), policy_signature, directory, "policy"
    )
    signature_results: dict[str, bool] = {}
    key_digests: dict[str, str] = {}
    for decision in decisions:
        identity = str(decision.get("witness_id", ""))
        public_key = witness_public_keys.get(identity)
        try:
            signature = base64.b64decode(decision.get("signature", ""), validate=True)
        except (TypeError, ValueError):
            signature = b""
        if public_key is None:
            signature_results[identity] = False
            key_digests[identity] = ""
            continue
        key_digests[identity] = digest(public_key.read_bytes())
        signature_results[identity] = _verify_signature(
            public_key,
            decision_payload(decision),
            signature,
            directory,
            identity or "unknown",
        )
    return evaluate_policy_witness(
        subject=subject,
        external_receipt=external_receipt,
        policy=policy,
        policy_signature_valid=policy_valid,
        decisions=decisions,
        signature_results=signature_results,
        key_digests=key_digests,
    )


__all__ = [
    "DECISION_SCHEMA",
    "DENIED_AUTHORITIES",
    "POLICY_SCHEMA",
    "REQUIRED_ORACLES",
    "REQUIRED_WITNESSES",
    "STATUS_HOLD",
    "STATUS_REHEARSED",
    "build_policy",
    "canonical",
    "decision_payload",
    "digest",
    "evaluate_policy_witness",
    "verify_policy_bundle",
]
