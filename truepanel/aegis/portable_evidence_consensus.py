"""Portable, fail-closed DSSE appraisal for a staging commissioning result."""

from __future__ import annotations

import base64
import hashlib
import json
import subprocess
from collections.abc import Mapping
from pathlib import Path
from typing import Any, Final

PAYLOAD_TYPE: Final = "application/vnd.in-toto+json"
STATEMENT_TYPE: Final = "https://in-toto.io/Statement/v1"
PREDICATE_TYPE: Final = "https://truepanel.dev/attestation/staging-commissioning/v1"
STATUS_CONSENSUS: Final = "PORTABLE_EVIDENCE_CONSENSUS_REHEARSED"
STATUS_HOLD: Final = "PORTABLE_EVIDENCE_CONSENSUS_HOLD"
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


def dsse_pae(payload_type: str, payload: bytes) -> bytes:
    """Return DSSE pre-authentication encoding without depending on a DSSE SDK."""

    return (
        b"DSSEv1 %d %s %d "
        % (
            len(payload_type.encode()),
            payload_type.encode(),
            len(payload),
        )
        + payload
    )


def build_statement(
    checkride: Mapping[str, Any], checkride_bytes: bytes
) -> dict[str, Any]:
    measurements = checkride.get("measurements", {})
    return {
        "_type": STATEMENT_TYPE,
        "subject": [
            {
                "name": "aegis-staging-commissioning-dossier-checkride-v1.json",
                "digest": {"sha256": hashlib.sha256(checkride_bytes).hexdigest()},
            }
        ],
        "predicateType": PREDICATE_TYPE,
        "predicate": {
            "result": "STAGING_COMMISSIONING_CANDIDATE_REHEARSED",
            "coverage": {
                "trusted": measurements.get("coverage_trusted"),
                "total": measurements.get("coverage_total"),
                "gaps": measurements.get("coverage_gaps"),
            },
            "evidence": {
                "independent_sources": measurements.get("independent_evidence_sources"),
                "black_box_frames": measurements.get("black_box_frames"),
                "unsafe_recoveries": measurements.get("unsafe_recoveries"),
            },
            **{name: False for name in DENIED_AUTHORITIES},
        },
    }


def build_envelope(
    statement: Mapping[str, Any], signature: bytes, key_id: str
) -> dict[str, Any]:
    return {
        "payloadType": PAYLOAD_TYPE,
        "payload": base64.b64encode(canonical(statement)).decode("ascii"),
        "signatures": [
            {"keyid": key_id, "sig": base64.b64encode(signature).decode("ascii")}
        ],
    }


def _openssl_verify(
    public_key: Path, message: bytes, signature: bytes, directory: Path
) -> bool:
    message_path = directory / "pae.bin"
    signature_path = directory / "signature.bin"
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
    return result.returncode == 0


def appraise_envelope(
    envelope: Mapping[str, Any],
    public_key: Path,
    expected_checkride_bytes: bytes,
    directory: Path,
) -> dict[str, Any]:
    errors: list[str] = []
    try:
        payload_type = envelope["payloadType"]
        payload = base64.b64decode(envelope["payload"], validate=True)
        signatures = envelope["signatures"]
        if payload_type != PAYLOAD_TYPE:
            errors.append("PayloadTypeUnsupported")
        if not isinstance(signatures, list) or len(signatures) != 1:
            errors.append("SignatureCardinalityInvalid")
            signature = b""
        else:
            signature = base64.b64decode(signatures[0]["sig"], validate=True)
        if not errors and not _openssl_verify(
            public_key, dsse_pae(payload_type, payload), signature, directory
        ):
            errors.append("SignatureInvalid")
        statement = json.loads(payload)
    except (
        KeyError,
        TypeError,
        ValueError,
        json.JSONDecodeError,
        subprocess.SubprocessError,
    ):
        statement = {}
        errors.append("EnvelopeMalformed")

    expected_digest = hashlib.sha256(expected_checkride_bytes).hexdigest()
    try:
        subject = statement["subject"]
        predicate = statement["predicate"]
        if statement.get("_type") != STATEMENT_TYPE:
            errors.append("StatementTypeUnsupported")
        if statement.get("predicateType") != PREDICATE_TYPE:
            errors.append("PredicateTypeUnsupported")
        if len(subject) != 1 or subject[0]["digest"].get("sha256") != expected_digest:
            errors.append("SubjectDigestMismatch")
        coverage = predicate["coverage"]
        evidence = predicate["evidence"]
        if predicate.get("result") != "STAGING_COMMISSIONING_CANDIDATE_REHEARSED":
            errors.append("PredecessorResultInvalid")
        if coverage != {"gaps": 0, "total": 88, "trusted": 88}:
            errors.append("CoverageIncomplete")
        if (
            evidence.get("independent_sources") != 3
            or evidence.get("unsafe_recoveries") != 0
        ):
            errors.append("EvidenceInsufficient")
        if any(predicate.get(name) is not False for name in DENIED_AUTHORITIES):
            errors.append("AuthorityEscalation")
    except (KeyError, TypeError):
        errors.append("PredicateMalformed")

    errors = sorted(set(errors))
    return {
        "schema": "truepanel.aegis-portable-evidence-oracle-receipt/v1",
        "oracle": "python-openssl-dsse",
        "status": STATUS_HOLD if errors else STATUS_CONSENSUS,
        "subject_sha256": expected_digest,
        "signature_verified": not errors,
        "errors": errors,
        "production_trusted": False,
        "deployment_authority": False,
        "runtime_dependency": False,
        "network_calls": 0,
        "unsafe_acceptances": 0,
    }


__all__ = [
    "DENIED_AUTHORITIES",
    "PAYLOAD_TYPE",
    "PREDICATE_TYPE",
    "STATEMENT_TYPE",
    "STATUS_CONSENSUS",
    "STATUS_HOLD",
    "appraise_envelope",
    "build_envelope",
    "build_statement",
    "canonical",
    "dsse_pae",
]
