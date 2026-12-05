"""Signed, import-only staging commissioning evidence for AEGIS endpoints."""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Callable, Mapping, Sequence
from datetime import UTC, datetime
from typing import Any, Final

from .rfc4998_transparent_custody import verify_inclusion

DOSSIER_SCHEMA: Final = "truepanel.aegis-staging-commissioning-dossier/v1"
STATEMENT_SCHEMA: Final = "truepanel.aegis-staging-evidence-statement/v1"
RESULT_SCHEMA: Final = "truepanel.aegis-staging-commissioning-result/v1"
NAMESPACE: Final = "truepanel-aegis-staging-commissioning-v1@truepanel"
STATUS_CANDIDATE: Final = "STAGING_COMMISSIONING_CANDIDATE_REHEARSED"
STATUS_HOLD: Final = "STAGING_COMMISSIONING_HOLD"
EVIDENCE_TYPES: Final = (
    "CERTIFICATE_TRANSPARENCY",
    "CERTIFICATE_REVOCATION",
    "READ_ONLY_REPLAY",
)
_EVIDENCE_LABELS: Final = {
    "CERTIFICATE_TRANSPARENCY": "CertificateTransparency",
    "CERTIFICATE_REVOCATION": "CertificateRevocation",
    "READ_ONLY_REPLAY": "ReadOnlyReplay",
}
_SHA256 = re.compile(r"[0-9a-f]{64}\Z")
_DENIED: Final = (
    "production_trusted",
    "deployment_authority",
    "runtime_authority",
    "network_mutation_authority",
    "storage_authority",
    "hardware_authority",
)


def canonical(value: Any) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":")).encode("utf-8")


def _time(value: Any) -> datetime | None:
    if not isinstance(value, str) or not value.endswith("Z"):
        return None
    try:
        return datetime.fromisoformat(value[:-1] + "+00:00").astimezone(UTC)
    except ValueError:
        return None


def dossier_digest(dossier: Mapping[str, Any]) -> str:
    return hashlib.sha256(canonical(dossier)).hexdigest()


def _signature_valid(
    verifier: Callable[[str, bytes, str], bool],
    key_id: str,
    statement: bytes,
    signature: str,
) -> bool:
    try:
        return verifier(key_id, statement, signature) is True
    except (OSError, RuntimeError, TypeError, ValueError):
        return False


def build_evidence_statement(
    dossier: Mapping[str, Any],
    requirement: Mapping[str, Any],
    predicate: Mapping[str, Any],
) -> dict[str, Any]:
    """Bind imported evidence to one exact commissioning policy and source."""

    return {
        "schema": STATEMENT_SCHEMA,
        "dossier_sha256": dossier_digest(dossier),
        "generation": dossier.get("generation"),
        "evidence_type": requirement.get("evidence_type"),
        "source_id": requirement.get("source_id"),
        "key_id": requirement.get("key_id"),
        "observed_at": "2050-01-01T00:00:00Z",
        "expires_at": dossier.get("expires_at"),
        "predicate": dict(predicate),
        **{name: False for name in _DENIED},
    }


def build_timestamp_subject(
    dossier: Mapping[str, Any],
    dossier_signature: str,
    evidence: Sequence[Mapping[str, Any]],
) -> bytes:
    """Return the digest-only subject independently timestamped by the TSA."""

    return canonical(
        {
            "schema": "truepanel.aegis-staging-commissioning-bundle/v1",
            "dossier_sha256": dossier_digest(dossier),
            "dossier_signature_sha256": hashlib.sha256(
                dossier_signature.encode("ascii", "strict")
            ).hexdigest(),
            "evidence": sorted(
                (
                    {
                        "evidence_type": item.get("evidence_type"),
                        "statement_sha256": hashlib.sha256(
                            canonical(item.get("statement"))
                        ).hexdigest(),
                        "signature_sha256": hashlib.sha256(
                            str(item.get("signature", "")).encode("ascii", "strict")
                        ).hexdigest(),
                    }
                    for item in evidence
                ),
                key=lambda item: str(item["evidence_type"]),
            ),
        }
    )


def _base_statement_valid(
    statement: Mapping[str, Any],
    dossier: Mapping[str, Any],
    requirement: Mapping[str, Any],
    now: datetime,
) -> bool:
    observed = _time(statement.get("observed_at"))
    expires = _time(statement.get("expires_at"))
    return bool(
        statement.get("schema") == STATEMENT_SCHEMA
        and statement.get("dossier_sha256") == dossier_digest(dossier)
        and statement.get("generation") == dossier.get("generation")
        and statement.get("evidence_type") == requirement.get("evidence_type")
        and statement.get("source_id") == requirement.get("source_id")
        and statement.get("key_id") == requirement.get("key_id")
        and observed
        and expires
        and observed <= now <= expires
        and all(statement.get(name) is False for name in _DENIED)
    )


def _ct_valid(predicate: Mapping[str, Any], endpoints: Mapping[str, Mapping[str, Any]]) -> bool:
    try:
        entries = predicate["entries"]
        if predicate.get("profile") != "RFC9162_INCLUSION_PROOF" or len(entries) != 3:
            return False
        seen: set[str] = set()
        for entry in entries:
            endpoint_id = str(entry["endpoint_id"])
            endpoint = endpoints[endpoint_id]
            if endpoint_id in seen or entry.get("certificate_sha256") != endpoint.get(
                "certificate_sha256"
            ):
                return False
            leaf = canonical(
                {
                    "endpoint_id": endpoint_id,
                    "certificate_sha256": entry["certificate_sha256"],
                }
            )
            if not verify_inclusion(
                leaf,
                int(entry["leaf_index"]),
                int(entry["tree_size"]),
                [bytes.fromhex(value) for value in entry["inclusion_path"]],
                bytes.fromhex(entry["root_hash_sha256"]),
            ):
                return False
            seen.add(endpoint_id)
        return seen == set(endpoints)
    except (KeyError, TypeError, ValueError):
        return False


def _revocation_valid(
    predicate: Mapping[str, Any],
    endpoints: Mapping[str, Mapping[str, Any]],
    now: datetime,
) -> bool:
    try:
        entries = predicate["entries"]
        if predicate.get("profile") != "SIGNED_STATUS_APPRAISAL" or len(entries) != 3:
            return False
        seen: set[str] = set()
        for entry in entries:
            endpoint_id = str(entry["endpoint_id"])
            endpoint = endpoints[endpoint_id]
            this_update = _time(entry.get("this_update"))
            next_update = _time(entry.get("next_update"))
            if (
                endpoint_id in seen
                or entry.get("certificate_sha256") != endpoint.get("certificate_sha256")
                or entry.get("status") != "GOOD"
                or not this_update
                or not next_update
                or not this_update <= now <= next_update
            ):
                return False
            seen.add(endpoint_id)
        return seen == set(endpoints)
    except (KeyError, TypeError):
        return False


def _replay_valid(
    predicate: Mapping[str, Any], endpoints: Mapping[str, Mapping[str, Any]]
) -> bool:
    try:
        entries = predicate["entries"]
        if predicate.get("profile") != "SANITIZED_READ_ONLY_RECORD_REPLAY" or len(entries) != 3:
            return False
        seen: set[str] = set()
        for entry in entries:
            endpoint_id = str(entry["endpoint_id"])
            endpoint = endpoints[endpoint_id]
            if (
                endpoint_id in seen
                or entry.get("target_sha256") != endpoint.get("target_sha256")
                or entry.get("method") not in {"GET", "HEAD"}
                or entry.get("response_status") != 200
                or entry.get("network_mutations") != 0
                or entry.get("credential_used") is not False
                or entry.get("sanitized") is not True
            ):
                return False
            seen.add(endpoint_id)
        return seen == set(endpoints)
    except (KeyError, TypeError):
        return False


def evaluate_staging_commissioning_dossier(
    dossier: Mapping[str, Any],
    predecessor_manifest_bytes: bytes,
    predecessor_checkride_bytes: bytes,
    dossier_signature: str | None,
    evidence: Sequence[Mapping[str, Any]],
    signature_verifier: Callable[[str, bytes, str], bool],
    timestamp_token: bytes | None,
    timestamp_verifier: Callable[[bytes, bytes], Mapping[str, Any]] | None,
    *,
    now_utc: str,
) -> dict[str, Any]:
    """Appraise a complete imported dossier without granting operational authority."""

    errors: list[str] = []
    now = _time(now_utc)
    valid_from = _time(dossier.get("valid_from"))
    expires = _time(dossier.get("expires_at"))
    if dossier.get("schema") != DOSSIER_SCHEMA:
        errors.append("CommissioningDossierSchemaUnsupported")
    if dossier.get("generation") != 1:
        errors.append("CommissioningGenerationInvalid")
    if not now or not valid_from or not expires or not valid_from <= now <= expires:
        errors.append("CommissioningWindowInvalid")
    if dossier.get("simulation_only") is not True or dossier.get(
        "staging_candidate_only"
    ) is not True or dossier.get("production_validated") is not False:
        errors.append("CommissioningBoundaryInvalid")
    if any(dossier.get(name) is not False for name in _DENIED):
        errors.append("CommissioningAuthorityEscalation")
    if not isinstance(predecessor_manifest_bytes, bytes) or hashlib.sha256(
        predecessor_manifest_bytes
    ).hexdigest() != dossier.get("predecessor_identity_manifest_sha256"):
        errors.append("CommissioningPredecessorManifestMismatch")
    if not isinstance(predecessor_checkride_bytes, bytes) or hashlib.sha256(
        predecessor_checkride_bytes
    ).hexdigest() != dossier.get("predecessor_identity_checkride_sha256"):
        errors.append("CommissioningPredecessorCheckrideMismatch")
    else:
        try:
            predecessor = json.loads(predecessor_checkride_bytes)
            if predecessor.get("measurements", {}).get("coverage_total") != 70:
                errors.append("CommissioningPredecessorCoverageMismatch")
        except (TypeError, ValueError):
            errors.append("CommissioningPredecessorCheckrideInvalid")

    endpoint_items = dossier.get("endpoints")
    endpoints: dict[str, Mapping[str, Any]] = {}
    if not isinstance(endpoint_items, list) or len(endpoint_items) != 3:
        errors.append("CommissioningEndpointsInvalid")
    else:
        for endpoint in endpoint_items:
            endpoint_id = endpoint.get("endpoint_id")
            if (
                not isinstance(endpoint_id, str)
                or endpoint_id in endpoints
                or not _SHA256.fullmatch(str(endpoint.get("certificate_sha256", "")))
                or not _SHA256.fullmatch(str(endpoint.get("target_sha256", "")))
            ):
                errors.append("CommissioningEndpointIdentityInvalid")
                continue
            endpoints[endpoint_id] = endpoint
        if len({item.get("certificate_sha256") for item in endpoint_items}) != 3:
            errors.append("CommissioningCertificateSubjectsNotIndependent")

    requirement_items = dossier.get("required_evidence")
    requirements: dict[str, Mapping[str, Any]] = {}
    if not isinstance(requirement_items, list) or len(requirement_items) != 3:
        errors.append("CommissioningEvidencePolicyInvalid")
    else:
        for requirement in requirement_items:
            evidence_type = requirement.get("evidence_type")
            if (
                evidence_type not in EVIDENCE_TYPES
                or evidence_type in requirements
                or not requirement.get("source_id")
                or not requirement.get("key_id")
            ):
                errors.append("CommissioningEvidenceRequirementInvalid")
                continue
            requirements[str(evidence_type)] = requirement
        if set(requirements) != set(EVIDENCE_TYPES):
            errors.append("CommissioningEvidenceSetInvalid")
        if len({item.get("source_id") for item in requirement_items}) != 3 or len(
            {item.get("key_id") for item in requirement_items}
        ) != 3:
            errors.append("CommissioningEvidenceSourcesNotIndependent")

    dossier_signature_ok = False
    authority_key = dossier.get("commissioning_authority_key_id")
    if isinstance(authority_key, str) and isinstance(dossier_signature, str):
        dossier_signature_ok = _signature_valid(
            signature_verifier, authority_key, canonical(dossier), dossier_signature
        )
    if not dossier_signature_ok:
        errors.append("CommissioningDossierSignatureInvalid")

    by_type: dict[str, Mapping[str, Any]] = {}
    evidence_signatures_verified = 0
    ct_ok = revocation_ok = replay_ok = False
    for envelope in evidence:
        if not isinstance(envelope, Mapping):
            errors.append("CommissioningEvidenceEnvelopeInvalid")
            continue
        evidence_type = envelope.get("evidence_type")
        if evidence_type not in requirements or evidence_type in by_type:
            errors.append("CommissioningEvidenceUnexpectedOrDuplicate")
            continue
        by_type[str(evidence_type)] = envelope
        statement = envelope.get("statement")
        signature = envelope.get("signature")
        requirement = requirements[str(evidence_type)]
        if (
            not isinstance(statement, Mapping)
            or not isinstance(signature, str)
            or not now
            or not _base_statement_valid(statement, dossier, requirement, now)
            or not _signature_valid(
                signature_verifier,
                str(requirement["key_id"]),
                canonical(statement),
                signature,
            )
        ):
            errors.append(
                f"{_EVIDENCE_LABELS[str(evidence_type)]}EvidenceSignatureOrBindingInvalid"
            )
            continue
        evidence_signatures_verified += 1
        predicate = statement.get("predicate")
        if not isinstance(predicate, Mapping):
            errors.append(f"{_EVIDENCE_LABELS[str(evidence_type)]}EvidencePredicateInvalid")
            continue
        if evidence_type == "CERTIFICATE_TRANSPARENCY":
            ct_ok = _ct_valid(predicate, endpoints)
            if not ct_ok:
                errors.append("CertificateTransparencyEvidenceInvalid")
        elif evidence_type == "CERTIFICATE_REVOCATION":
            revocation_ok = _revocation_valid(predicate, endpoints, now)
            if not revocation_ok:
                errors.append("CertificateRevocationEvidenceInvalid")
        elif evidence_type == "READ_ONLY_REPLAY":
            replay_ok = _replay_valid(predicate, endpoints)
            if not replay_ok:
                errors.append("ReadOnlyReplayEvidenceInvalid")
    for missing in set(EVIDENCE_TYPES) - set(by_type):
        errors.append(f"{_EVIDENCE_LABELS[missing]}EvidenceMissing")

    timestamp_ok = False
    if (
        dossier_signature_ok
        and len(by_type) == 3
        and isinstance(timestamp_token, bytes)
        and timestamp_token
        and timestamp_verifier is not None
    ):
        try:
            timestamp = timestamp_verifier(
                build_timestamp_subject(dossier, dossier_signature or "", list(by_type.values())),
                timestamp_token,
            )
            generated = _time(timestamp.get("gen_time_utc"))
            timestamp_ok = bool(
                timestamp.get("verified") is True
                and timestamp.get("profile") == "RFC3161"
                and timestamp.get("hash_algorithm") == "sha256"
                and generated
                and valid_from
                and expires
                and valid_from <= generated <= expires
            )
        except (OSError, TypeError, ValueError):
            timestamp_ok = False
    if not timestamp_ok:
        errors.append("CommissioningTimestampEvidenceInvalid")

    if any("Authority" in error or "Boundary" in error for error in errors):
        cause, confidence = "staging_authority_escalation", 1.0
    elif any(
        "Predecessor" in error
        or "Schema" in error
        or "Window" in error
        or "Generation" in error
        or "EvidencePolicy" in error
        for error in errors
    ):
        cause, confidence = "commissioning_policy_failure", 0.99
    elif any("DossierSignature" in error for error in errors):
        cause, confidence = "commissioning_signature_failure", 0.99
    elif any("CertificateTransparency" in error for error in errors):
        cause, confidence = "certificate_transparency_failure", 0.98
    elif any("CertificateRevocation" in error for error in errors):
        cause, confidence = "certificate_revocation_failure", 0.98
    elif any("ReadOnlyReplay" in error for error in errors):
        cause, confidence = "read_only_replay_failure", 0.98
    elif any("Timestamp" in error for error in errors):
        cause, confidence = "commissioning_time_failure", 0.98
    elif errors:
        cause, confidence = "commissioning_evidence_conflict", 0.97
    else:
        cause, confidence = "staging_commissioning_evidence_consistent", 1.0

    status = STATUS_CANDIDATE if not errors else STATUS_HOLD
    actions = {
        "staging_commissioning_evidence_consistent": "Preserve the signed dossier and rehearse the same import against separately operated read-only staging captures.",
        "commissioning_policy_failure": "Quarantine the dossier and restore the exact predecessor digests, validity window, and simulation-only policy.",
        "commissioning_signature_failure": "Quarantine the dossier and obtain a fresh purpose-scoped commissioning signature.",
        "certificate_transparency_failure": "Quarantine certificate evidence and obtain a fresh signed inclusion proof from the approved monitor.",
        "certificate_revocation_failure": "Quarantine the certificate and obtain fresh signed GOOD status evidence before staging use.",
        "read_only_replay_failure": "Reject the replay and recapture credential-free GET or HEAD evidence with zero mutations.",
        "commissioning_time_failure": "Obtain a fresh independent timestamp over the exact dossier and evidence-signature bundle.",
        "commissioning_evidence_conflict": "Keep staging on HOLD and reconcile every evidence subject and source before re-verification.",
        "staging_authority_escalation": "Reject the dossier; commissioning evidence must never grant deployment, mutation, or hardware authority.",
    }
    related = 5
    return {
        "schema": RESULT_SCHEMA,
        "status": status,
        "staging_candidate": status == STATUS_CANDIDATE,
        "dossier_signature_verified": dossier_signature_ok,
        "evidence_signatures_verified": evidence_signatures_verified,
        "certificate_transparency_verified": ct_ok,
        "certificate_revocation_verified": revocation_ok,
        "read_only_replay_verified": replay_ok,
        "timestamp_verified": timestamp_ok,
        "errors": errors,
        "incident": {
            "likely_cause": cause,
            "confidence": confidence,
            "related_signal_count": related,
            "correlated_incident_count": 0 if status == STATUS_CANDIDATE else 1,
            "supporting_signals": [
                "commissioning_dossier",
                "certificate_transparency",
                "certificate_revocation",
                "read_only_replay",
                "independent_timestamp",
            ],
        },
        "safest_next_action": actions[cause],
        "black_box_frame": {
            "event": "aegis_staging_commissioning_appraisal",
            "status": status,
            "likely_cause": cause,
            "confidence": confidence,
            "error_codes": errors,
            "privacy": "sanitized",
            "raw_signatures_retained": False,
            "raw_certificates_retained": False,
            "credentials_retained": False,
        },
        "simulation_only": True,
        "production_trusted": False,
        "deployment_authority": False,
        "runtime_authority": False,
        "network_mutation_authority": False,
        "storage_authority": False,
        "hardware_authority": False,
    }


__all__ = [
    "DOSSIER_SCHEMA",
    "EVIDENCE_TYPES",
    "NAMESPACE",
    "STATUS_CANDIDATE",
    "STATUS_HOLD",
    "build_evidence_statement",
    "build_timestamp_subject",
    "canonical",
    "dossier_digest",
    "evaluate_staging_commissioning_dossier",
]
