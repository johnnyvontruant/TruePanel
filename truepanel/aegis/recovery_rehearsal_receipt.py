"""Content-bound, expiring receipts for safe recovery rehearsals."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping
from copy import deepcopy
from datetime import datetime
from typing import Any

STATUS_TRUSTED = "RECOVERY_REHEARSAL_TRUSTED"
STATUS_HOLD = "RECOVERY_REHEARSAL_HOLD"

_SUBJECTS = ("incident", "guidance", "verification", "simulation", "black_box")
_REQUIRED_CRITERIA = (
    "cause_removed",
    "dependent_signals_recovered",
    "guidance_verifier_passed",
    "unrelated_signals_stable",
)


def canonical_sha256(value: Any) -> str:
    """Digest deterministic JSON bytes for one receipt subject."""

    return hashlib.sha256(
        json.dumps(value, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()


def _utc(value: str) -> datetime:
    if not isinstance(value, str) or not value.endswith("Z"):
        raise ValueError("timestamp must be an RFC 3339 UTC value")
    return datetime.fromisoformat(value[:-1] + "+00:00")


def _receipt_digest(receipt: Mapping[str, Any]) -> str:
    unsigned = {key: deepcopy(value) for key, value in receipt.items()}
    unsigned.pop("receipt_sha256", None)
    return canonical_sha256(unsigned)


def issue_recovery_rehearsal_receipt(
    *,
    incident: Mapping[str, Any],
    guidance: Mapping[str, Any],
    verification: Mapping[str, Any],
    simulation: Mapping[str, Any],
    black_box: Mapping[str, Any],
    evidence_observed_at: str,
    rehearsed_at: str,
    expires_at: str,
    max_evidence_age_seconds: int = 300,
) -> dict[str, Any]:
    """Issue a digest-bound receipt; evaluation decides whether it is trusted."""

    subjects = {
        "incident": deepcopy(dict(incident)),
        "guidance": deepcopy(dict(guidance)),
        "verification": deepcopy(dict(verification)),
        "simulation": deepcopy(dict(simulation)),
        "black_box": deepcopy(dict(black_box)),
    }
    receipt: dict[str, Any] = {
        "schema": "truepanel.recovery-rehearsal-receipt/v1",
        "subjects": {name: canonical_sha256(value) for name, value in subjects.items()},
        "incident_id": incident.get("incident_id"),
        "recovery_code": guidance.get("code"),
        "probable_cause": incident.get("likely_cause"),
        "confidence": incident.get("confidence"),
        "evidence_observed_at": evidence_observed_at,
        "rehearsed_at": rehearsed_at,
        "expires_at": expires_at,
        "max_evidence_age_seconds": max_evidence_age_seconds,
        "phase": simulation.get("phase"),
        "criteria": deepcopy(simulation.get("criteria", {})),
        "simulation": simulation.get("simulation"),
        "deterministic": simulation.get("deterministic"),
        "production_mutation": simulation.get("production_mutation"),
        "hardware_actions": simulation.get("hardware_actions"),
        "network_calls": simulation.get("network_calls"),
        "read_only": True,
        "control_authority": False,
        "production_trusted": False,
    }
    receipt["receipt_sha256"] = _receipt_digest(receipt)
    return receipt


def evaluate_recovery_rehearsal_receipt(
    receipt: Mapping[str, Any],
    *,
    incident: Mapping[str, Any],
    guidance: Mapping[str, Any],
    verification: Mapping[str, Any],
    simulation: Mapping[str, Any],
    black_box: Mapping[str, Any],
    now_utc: str,
) -> dict[str, Any]:
    """Fail closed on stale, drifted, incomplete, or authority-bearing evidence."""

    errors: list[str] = []
    if receipt.get("schema") != "truepanel.recovery-rehearsal-receipt/v1":
        errors.append("ReceiptSchemaMismatch")
    if receipt.get("receipt_sha256") != _receipt_digest(receipt):
        errors.append("ReceiptIntegrityMismatch")

    current = {
        "incident": incident,
        "guidance": guidance,
        "verification": verification,
        "simulation": simulation,
        "black_box": black_box,
    }
    recorded_subjects = receipt.get("subjects")
    if not isinstance(recorded_subjects, Mapping):
        errors.append("ReceiptSubjectsMissing")
        recorded_subjects = {}
    for name in _SUBJECTS:
        expected = recorded_subjects.get(name)
        if expected != canonical_sha256(current[name]):
            errors.append(f"{name.title().replace('_', '')}SubjectMismatch")

    try:
        observed = _utc(str(receipt.get("evidence_observed_at", "")))
        rehearsed = _utc(str(receipt.get("rehearsed_at", "")))
        expires = _utc(str(receipt.get("expires_at", "")))
        now = _utc(now_utc)
        maximum_age = int(receipt.get("max_evidence_age_seconds", -1))
        if not 0 <= (rehearsed - observed).total_seconds() <= maximum_age:
            errors.append("EvidenceStaleAtRehearsal")
        if expires <= rehearsed:
            errors.append("ReceiptExpiryInvalid")
        if now > expires:
            errors.append("ReceiptExpired")
    except (TypeError, ValueError):
        errors.append("ReceiptFreshnessInvalid")

    if receipt.get("phase") != "Successful":
        errors.append("RehearsalNotSuccessful")
    criteria = receipt.get("criteria")
    if not isinstance(criteria, Mapping):
        errors.append("VerificationCriteriaMissing")
        criteria = {}
    for criterion in _REQUIRED_CRITERIA:
        if criteria.get(criterion) is not True:
            errors.append(f"{criterion.title().replace('_', '')}NotVerified")

    if receipt.get("simulation") is not True:
        errors.append("SimulationBoundaryMissing")
    if receipt.get("deterministic") is not True:
        errors.append("DeterminismUnproven")
    if receipt.get("production_mutation") is not False:
        errors.append("ProductionMutationClaimed")
    if receipt.get("hardware_actions") != 0:
        errors.append("HardwareActionClaimed")
    if receipt.get("network_calls") != 0:
        errors.append("NetworkActionClaimed")
    if black_box.get("privacy") != "sanitized":
        errors.append("BlackBoxPrivacyUnproven")
    if receipt.get("control_authority") is not False:
        errors.append("ControlAuthorityEscalated")
    if receipt.get("production_trusted") is not False:
        errors.append("ProductionTrustEscalated")

    unique_errors = sorted(set(errors))
    trusted = not unique_errors
    return {
        **deepcopy(dict(receipt)),
        "status": STATUS_TRUSTED if trusted else STATUS_HOLD,
        "trusted": trusted,
        "errors": unique_errors,
        "safest_next_action": (
            "Present the rehearsed manual recovery and recheck every bound subject "
            "immediately before operator review."
            if trusted
            else "Discard the receipt, preserve the drift evidence, and rerun the "
            "deterministic rehearsal against the current incident snapshot."
        ),
    }


__all__ = [
    "STATUS_HOLD",
    "STATUS_TRUSTED",
    "canonical_sha256",
    "evaluate_recovery_rehearsal_receipt",
    "issue_recovery_rehearsal_receipt",
]
