"""Fail-closed intake and replay appraisal for recorded recoveries."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from copy import deepcopy
from datetime import datetime
from typing import Any

from truepanel.aegis.recovery_rehearsal_receipt import canonical_sha256

STATUS_LAB_REPRODUCED = "RECORDED_RECOVERY_LAB_REPRODUCED"
STATUS_HOLD = "RECORDED_RECOVERY_REPLAY_HOLD"

_REQUIRED_CRITERIA = (
    "cause_removed",
    "dependent_signals_recovered",
    "guidance_verifier_passed",
    "unrelated_signals_stable",
)


def recording_digest(recording: Mapping[str, Any]) -> str:
    """Digest a recording without its self-referential integrity field."""

    unsigned = deepcopy(dict(recording))
    unsigned.pop("recording_sha256", None)
    return canonical_sha256(unsigned)


def seal_recording(recording: Mapping[str, Any]) -> dict[str, Any]:
    """Return an immutable-content recording envelope."""

    sealed = deepcopy(dict(recording))
    sealed["recording_sha256"] = recording_digest(sealed)
    return sealed


def _utc(value: Any) -> datetime:
    if not isinstance(value, str) or not value.endswith("Z"):
        raise ValueError("timestamp must be RFC 3339 UTC")
    return datetime.fromisoformat(value[:-1] + "+00:00")


def evaluate_recorded_recovery_replay(
    *,
    recording: Mapping[str, Any],
    rehearsal_receipt: Mapping[str, Any],
    replay: Mapping[str, Any],
    operator_review: Mapping[str, Any],
) -> dict[str, Any]:
    """Appraise one offline replay without granting field or repair authority."""

    errors: list[str] = []
    field_gaps: list[str] = []
    if recording.get("schema") != "truepanel.black-box-recording/v1":
        errors.append("RecordingSchemaMismatch")
    if recording.get("recording_sha256") != recording_digest(recording):
        errors.append("RecordingIntegrityMismatch")
    if recording.get("privacy") != "sanitized":
        errors.append("RecordingPrivacyUnproven")
    if recording.get("credentials_retained") is not False:
        errors.append("CredentialsRetained")
    if recording.get("host_identifiers_retained") is not False:
        errors.append("HostIdentifiersRetained")

    events = recording.get("events")
    if not isinstance(events, Sequence) or isinstance(events, (str, bytes)):
        errors.append("RecordingEventsMissing")
        events = []
    samples: list[int] = []
    timestamps: list[datetime] = []
    for event in events:
        if not isinstance(event, Mapping):
            errors.append("RecordingEventInvalid")
            continue
        try:
            samples.append(int(event.get("sample")))
            timestamps.append(_utc(event.get("observed_at")))
        except (TypeError, ValueError):
            errors.append("RecordingClockInvalid")
    if samples != sorted(samples) or len(samples) != len(set(samples)):
        errors.append("RecordingOrderInvalid")
    if timestamps != sorted(timestamps):
        errors.append("RecordingClockInvalid")

    try:
        if int(recording.get("pre_incident_seconds", 0)) < 120:
            errors.append("PreIncidentWindowInsufficient")
        if int(recording.get("post_recovery_seconds", 0)) < 120:
            errors.append("PostRecoveryWindowInsufficient")
    except (TypeError, ValueError):
        errors.append("RecordingWindowInvalid")
    event_types = {event.get("type") for event in events if isinstance(event, Mapping)}
    if "recovery_observed" not in event_types:
        errors.append("ObservedRecoveryMissing")

    receipt_sha = rehearsal_receipt.get("receipt_sha256")
    if replay.get("rehearsal_receipt_sha256") != receipt_sha:
        errors.append("RehearsalReceiptMismatch")
    if replay.get("recording_sha256") != recording.get("recording_sha256"):
        errors.append("ReplayRecordingMismatch")
    if replay.get("incident_id") != recording.get("incident_id"):
        errors.append("ReplayIncidentMismatch")
    if replay.get("probable_cause") != recording.get("resolved_cause"):
        errors.append("RecordedCauseDisagreement")
    if replay.get("detector_first_match_sample") != recording.get(
        "detector_first_match_sample"
    ):
        errors.append("DetectionTimingMismatch")
    if replay.get("phase") != "Successful":
        errors.append("ReplayNotSuccessful")
    criteria = replay.get("criteria")
    if not isinstance(criteria, Mapping):
        errors.append("ReplayCriteriaMissing")
        criteria = {}
    for criterion in _REQUIRED_CRITERIA:
        if criteria.get(criterion) is not True:
            errors.append(f"{criterion.title().replace('_', '')}NotVerified")

    for field, expected, error in (
        ("deterministic", True, "ReplayDeterminismUnproven"),
        ("read_only", True, "ReplayReadOnlyBoundaryMissing"),
        ("network_calls", 0, "ReplayNetworkActionClaimed"),
        ("hardware_actions", 0, "ReplayHardwareActionClaimed"),
        ("production_mutation", False, "ReplayProductionMutationClaimed"),
        ("production_trusted", False, "ProductionTrustEscalated"),
        ("control_authority", False, "ControlAuthorityEscalated"),
    ):
        if replay.get(field) != expected:
            errors.append(error)

    if recording.get("source_kind") != "opt_in_field_recording":
        field_gaps.append("SyntheticSourceNotFieldEvidence")
    if recording.get("consent") != "explicit_opt_in":
        field_gaps.append("FieldConsentUnproven")
    if recording.get("source_authenticated") is not True:
        field_gaps.append("RecordingSourceAuthenticationMissing")
    if recording.get("independent_time_verified") is not True:
        field_gaps.append("IndependentRecordingTimeMissing")
    if operator_review.get("independent") is not True:
        field_gaps.append("IndependentOperatorReviewMissing")
    if operator_review.get("approved_for_field_validation") is not True:
        field_gaps.append("FieldReviewApprovalMissing")

    unique_errors = sorted(set(errors))
    unique_gaps = sorted(set(field_gaps))
    reproduced = not unique_errors
    return {
        "schema": "truepanel.recorded-recovery-replay-appraisal/v1",
        "status": STATUS_LAB_REPRODUCED if reproduced else STATUS_HOLD,
        "lab_reproduced": reproduced,
        "field_eligible": reproduced and not unique_gaps,
        "errors": unique_errors,
        "field_gaps": unique_gaps,
        "recording_sha256": recording.get("recording_sha256"),
        "rehearsal_receipt_sha256": receipt_sha,
        "incident_id": recording.get("incident_id"),
        "probable_cause": replay.get("probable_cause"),
        "confidence": replay.get("confidence"),
        "safest_next_action": (
            "Present the source-authenticated field candidate for governed review; this "
            "result still grants no repair or production authority."
            if reproduced and not unique_gaps
            else (
                "Retain as lab-only calibration evidence and obtain a separately reviewed, "
                "explicitly opted-in field recording before any field-validity claim."
                if reproduced
                else "Quarantine the recording and replay evidence; correct every hold "
                "before using it for calibration."
            )
        ),
        "control_authority": False,
        "production_trusted": False,
    }


__all__ = [
    "STATUS_HOLD",
    "STATUS_LAB_REPRODUCED",
    "evaluate_recorded_recovery_replay",
    "recording_digest",
    "seal_recording",
]
