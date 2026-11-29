"""Fail-closed quorum policy for publishing recovered AEGIS trust evidence."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Callable, Mapping, Sequence
from typing import Any, Final

SCHEMA: Final = "truepanel.aegis-recovery-root-publication-quorum/v1"
STATEMENT_TYPE: Final = "https://in-toto.io/Statement/v1"
PREDICATE_TYPE: Final = (
    "https://truepanel.dev/attestations/aegis-recovery-root-publication-quorum/v1"
)
NAMESPACE: Final = "truepanel-aegis-recovery-root-publication-quorum-v1@truepanel"
PUBLISHER_IDS: Final = (
    "aegis-root-publisher-alpha@holodeck.invalid",
    "aegis-root-publisher-bravo@holodeck.invalid",
    "aegis-root-publisher-charlie@holodeck.invalid",
)
CHANNEL_IDS: Final = ("mirror-alpha", "mirror-bravo", "mirror-charlie")
THRESHOLD: Final = 2
RECOVERED_ROOT_VERSION: Final = 4
RECOVERY_PROFILE: Final = "PROACTIVE_2_OF_2_TO_2_OF_3_THEN_REVOKE"
STATUS_REHEARSED: Final = "RECOVERED_ROOT_PUBLICATION_QUORUM_REHEARSED"
STATUS_HOLD: Final = "RECOVERED_ROOT_PUBLICATION_QUORUM_HOLD"
_DENIED: Final = (
    "production_trusted",
    "runtime_authority",
    "deployment_authority",
    "hardware_authority",
    "network_authority",
    "storage_authority",
)


def canonical_bytes(value: Any) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":")).encode("utf-8")


def sha256_bytes(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def build_publication_statement(
    *,
    predecessor_evidence_sha256: str,
    recovered_root_version: int = RECOVERED_ROOT_VERSION,
) -> dict[str, Any]:
    """Build the exact statement every simulated publisher must serve."""
    if len(predecessor_evidence_sha256) != 64:
        raise ValueError("RecoveryRootPublicationPredecessorEvidenceInvalid")
    reference = {
        "schema": "truepanel.aegis-recovered-root-reference/v1",
        "recovered_root_version": recovered_root_version,
        "recovery_evidence_sha256": predecessor_evidence_sha256,
        "recovery_profile": RECOVERY_PROFILE,
    }
    reference_sha256 = sha256_bytes(canonical_bytes(reference))
    return {
        "_type": STATEMENT_TYPE,
        "subject": [
            {
                "name": "truepanel-aegis-recovered-root-reference.json",
                "digest": {"sha256": reference_sha256},
            }
        ],
        "predicateType": PREDICATE_TYPE,
        "predicate": {
            "schema": SCHEMA,
            "recovered_root_reference": reference,
            "predecessor_evidence_sha256": predecessor_evidence_sha256,
            "publisher_roster": list(PUBLISHER_IDS),
            "publication_channels": list(CHANNEL_IDS),
            "publisher_threshold": THRESHOLD,
            "publication_policy": "TWO_OF_THREE_EXACT_CONTENT_QUORUM",
            "physical_publisher_independence": "SIMULATED_NOT_PRODUCTION_PROVEN",
            **{name: False for name in _DENIED},
        },
    }


def _statement_errors(
    statement: Mapping[str, Any], predecessor_evidence_sha256: str
) -> list[str]:
    errors: list[str] = []
    try:
        predicate = statement["predicate"]
        reference = predicate["recovered_root_reference"]
        subject = statement["subject"]
        expected = build_publication_statement(
            predecessor_evidence_sha256=predecessor_evidence_sha256
        )
        if statement != expected:
            errors.append("RecoveryRootPublicationStatementMismatch")
        if (
            not isinstance(subject, Sequence)
            or isinstance(subject, (str, bytes))
            or len(subject) != 1
            or subject[0]["digest"]["sha256"]
            != sha256_bytes(canonical_bytes(reference))
        ):
            errors.append("RecoveryRootPublicationSubjectDigestMismatch")
        if reference.get("recovered_root_version") != RECOVERED_ROOT_VERSION:
            errors.append("RecoveryRootPublicationVersionInvalid")
        if reference.get("recovery_evidence_sha256") != predecessor_evidence_sha256:
            errors.append("RecoveryRootPublicationEvidenceMismatch")
        if predicate.get("publisher_threshold") != THRESHOLD:
            errors.append("RecoveryRootPublicationThresholdInvalid")
        if any(predicate.get(name) is not False for name in _DENIED):
            errors.append("RecoveryRootPublicationAuthorityEscalation")
    except (KeyError, TypeError, ValueError):
        errors.append("RecoveryRootPublicationStatementInvalid")
    return errors


def evaluate_publication_quorum(
    *,
    predecessor_evidence_sha256: str,
    statement: Mapping[str, Any],
    receipts: Sequence[Mapping[str, Any]] | None,
    verifier: Callable[[str, bytes, str], bool] | None,
) -> dict[str, Any]:
    """Require two distinct publishers and channels to serve identical bytes."""
    errors = _statement_errors(statement, predecessor_evidence_sha256)
    statement_bytes = canonical_bytes(statement)
    statement_sha256 = sha256_bytes(statement_bytes)
    valid_publishers: list[str] = []
    channels: list[str] = []
    seen_publishers: set[str] = set()
    seen_channels: set[str] = set()
    if (
        receipts is None
        or not isinstance(receipts, Sequence)
        or isinstance(receipts, (str, bytes))
    ):
        errors.append("RecoveryRootPublicationReceiptsRequired")
        receipts = []
    for receipt in receipts:
        try:
            if not isinstance(receipt, Mapping) or set(receipt) != {
                "publisher_id",
                "channel_id",
                "statement_sha256",
                "signature",
            }:
                raise ValueError("RecoveryRootPublicationReceiptInvalid")
            publisher_id = str(receipt["publisher_id"])
            channel_id = str(receipt["channel_id"])
            if publisher_id in seen_publishers:
                raise ValueError("RecoveryRootPublicationDuplicatePublisher")
            if channel_id in seen_channels:
                raise ValueError("RecoveryRootPublicationDuplicateChannel")
            seen_publishers.add(publisher_id)
            seen_channels.add(channel_id)
            if publisher_id not in PUBLISHER_IDS:
                raise ValueError("RecoveryRootPublicationPublisherUntrusted")
            expected_channel = CHANNEL_IDS[PUBLISHER_IDS.index(publisher_id)]
            if channel_id != expected_channel:
                raise ValueError("RecoveryRootPublicationChannelBindingInvalid")
            if receipt["statement_sha256"] != statement_sha256:
                raise ValueError("RecoveryRootPublicationSplitViewDetected")
            if verifier is None or not verifier(
                publisher_id, statement_bytes, str(receipt["signature"])
            ):
                raise ValueError("RecoveryRootPublicationSignatureInvalid")
            valid_publishers.append(publisher_id)
            channels.append(channel_id)
        except (KeyError, OSError, RuntimeError, TypeError, ValueError) as error:
            errors.append(str(error) or error.__class__.__name__)
    if len(set(valid_publishers)) < THRESHOLD:
        errors.append("RecoveryRootPublicationQuorumNotMet")
    status = STATUS_HOLD if errors else STATUS_REHEARSED
    return {
        "schema": SCHEMA,
        "status": status,
        "errors": sorted(set(errors)),
        "statement_sha256": statement_sha256,
        "predecessor_evidence_sha256": predecessor_evidence_sha256,
        "recovered_root_version": RECOVERED_ROOT_VERSION,
        "publisher_threshold": THRESHOLD,
        "valid_publishers": sorted(valid_publishers),
        "publication_channels": sorted(channels),
        "publisher_failure_tolerance": len(PUBLISHER_IDS) - THRESHOLD,
        "split_view_detected": any("SplitView" in error for error in errors),
        "physical_publisher_independence": False,
        **{name: False for name in _DENIED},
    }
