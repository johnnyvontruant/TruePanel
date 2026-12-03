"""Fail-closed governance, freshness, and partition policy for AEGIS publishers."""

from __future__ import annotations

from collections import Counter
from collections.abc import Mapping, Sequence
from datetime import UTC, datetime
from typing import Any, Final
from urllib.parse import urlparse

STATUS_REHEARSED: Final = "ENDPOINT_PARTITION_POLICY_REHEARSED"
STATUS_DEGRADED: Final = "ENDPOINT_PARTITION_POLICY_DEGRADED_REHEARSED"
STATUS_HOLD: Final = "ENDPOINT_PARTITION_POLICY_HOLD"
INVENTORY_SCHEMA: Final = "truepanel.aegis-endpoint-inventory/v1"
CONSENSUS_SCHEMA: Final = "truepanel.aegis-go-tuf-multirepo-oracle-receipt/v1"


def _time(value: object) -> datetime | None:
    if not isinstance(value, str):
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is None:
        return None
    return parsed.astimezone(UTC)


def _inventory_errors(inventory: Mapping[str, Any]) -> list[str]:
    errors: list[str] = []
    endpoints = inventory.get("endpoints")
    policy = inventory.get("policy")
    if inventory.get("schema") != INVENTORY_SCHEMA:
        errors.append("EndpointInventorySchemaMismatch")
    if not isinstance(endpoints, list) or len(endpoints) != 3:
        return [*errors, "ExactlyThreeEndpointsRequired"]
    if not isinstance(policy, Mapping) or policy.get("threshold") != 2:
        errors.append("EndpointThresholdPolicyMismatch")
    required_unique = (
        "endpoint_id",
        "uri",
        "operator_id",
        "trust_root_sha256",
        "network_failure_domain",
    )
    for field in required_unique:
        values = [item.get(field) for item in endpoints if isinstance(item, Mapping)]
        if len(values) != 3 or any(not isinstance(value, str) or not value for value in values):
            errors.append(f"Endpoint{field.title().replace('_', '')}Missing")
        elif len(set(values)) != 3:
            errors.append(f"Endpoint{field.title().replace('_', '')}NotIndependent")
    for endpoint in endpoints:
        if not isinstance(endpoint, Mapping):
            errors.append("EndpointDescriptorInvalid")
            continue
        uri = urlparse(str(endpoint.get("uri", "")))
        if uri.scheme != "https" or not uri.hostname:
            errors.append("EndpointHttpsUriRequired")
        if endpoint.get("read_only") is not True:
            errors.append("EndpointReadOnlyRequired")
        if endpoint.get("credential_required") is not False:
            errors.append("EndpointCredentialFreeReadRequired")
        digest = endpoint.get("trust_root_sha256")
        if not isinstance(digest, str) or len(digest) != 64:
            errors.append("EndpointTrustRootDigestInvalid")
        else:
            try:
                int(digest, 16)
            except ValueError:
                errors.append("EndpointTrustRootDigestInvalid")
    if inventory.get("governance_fixture") is not True:
        errors.append("EndpointGovernanceFixtureDisclosureRequired")
    if inventory.get("production_validated") is not False:
        errors.append("EndpointProductionValidationForbidden")
    return errors


def evaluate_endpoint_partition_policy(
    inventory: Mapping[str, Any],
    observations: Sequence[Mapping[str, Any]],
    consensus_receipt: Mapping[str, Any],
    *,
    reference_time: str,
    reference_time_attested: bool = True,
) -> dict[str, Any]:
    """Correlate endpoint evidence into one bounded incident and safe verdict."""
    errors = _inventory_errors(inventory)
    policy = inventory.get("policy") if isinstance(inventory.get("policy"), Mapping) else {}
    endpoints = inventory.get("endpoints") if isinstance(inventory.get("endpoints"), list) else []
    expected_ids = {item.get("endpoint_id") for item in endpoints if isinstance(item, Mapping)}
    expected_digest = consensus_receipt.get("target_sha256")
    if (
        consensus_receipt.get("schema") != CONSENSUS_SCHEMA
        or consensus_receipt.get("oracle") != "go-tuf-multirepo"
        or consensus_receipt.get("oracle_version") != "2.4.2"
        or consensus_receipt.get("threshold") != 2
        or consensus_receipt.get("exact_target_verified") is not True
        or consensus_receipt.get("unsafe_acceptances") != 0
    ):
        errors.append("Tap4ConsensusReceiptRequired")
    now = _time(reference_time)
    if now is None or reference_time_attested is not True:
        errors.append("AttestedReferenceTimeRequired")

    observation_ids = [item.get("endpoint_id") for item in observations]
    if len(observations) != 3 or set(observation_ids) != expected_ids or len(set(observation_ids)) != 3:
        errors.append("EndpointObservationRosterMismatch")

    max_age = int(policy.get("max_observation_age_seconds", 300))
    last_version = int(policy.get("last_trusted_metadata_version", 4))
    evidence: list[dict[str, Any]] = []
    fresh_matches: list[str] = []
    unavailable: list[str] = []
    frozen: list[str] = []
    divergent: list[str] = []
    rollback: list[str] = []
    authority = False
    for observation in observations:
        endpoint_id = str(observation.get("endpoint_id", "unknown"))
        state = observation.get("transport_state")
        observed_at = _time(observation.get("observed_at"))
        expires_at = _time(observation.get("timestamp_expires_at"))
        version = observation.get("metadata_version")
        age = None if now is None or observed_at is None else int((now - observed_at).total_seconds())
        expired = now is None or expires_at is None or expires_at <= now
        stale = age is None or age < 0 or age > max_age
        is_rollback = not isinstance(version, int) or version < last_version
        digest_matches = observation.get("target_sha256") == expected_digest
        authority = authority or any(
            observation.get(field) is not False
            for field in ("deployment_authority", "network_mutation_authority", "hardware_authority")
        )
        if state != "available":
            unavailable.append(endpoint_id)
            classification = "unavailable"
        elif is_rollback:
            rollback.append(endpoint_id)
            classification = "rollback"
        elif expired or stale:
            frozen.append(endpoint_id)
            classification = "freeze"
        elif not digest_matches:
            divergent.append(endpoint_id)
            classification = "split_view"
        else:
            fresh_matches.append(endpoint_id)
            classification = "fresh_match"
        evidence.append(
            {
                "endpoint_id": endpoint_id,
                "classification": classification,
                "transport_state": state,
                "metadata_version": version,
                "observation_age_seconds": age,
                "timestamp_expired": expired,
                "target_matches": digest_matches,
            }
        )
    if authority:
        errors.append("EndpointAuthorityEscalation")
    if rollback:
        errors.append("EndpointMetadataRollback")

    threshold = int(policy.get("threshold", 2)) if policy else 2
    quorum = len(fresh_matches) >= threshold
    if not quorum:
        errors.append("FreshIndependentQuorumRequired")

    fault_groups = {
        "publisher_freeze": frozen,
        "publisher_split_view": divergent,
        "endpoint_partition": unavailable,
        "metadata_rollback": rollback,
    }
    active_faults = [(cause, ids) for cause, ids in fault_groups.items() if ids]
    if errors:
        if "EndpointMetadataRollback" in errors:
            likely_cause, confidence = "metadata_rollback", 0.99
        elif frozen and not quorum:
            likely_cause, confidence = "publisher_freeze", 0.98
        elif divergent and not quorum:
            likely_cause, confidence = "publisher_split_view", 0.98
        elif unavailable and not quorum:
            likely_cause, confidence = "endpoint_partition", 0.96
        else:
            likely_cause, confidence = "endpoint_governance_or_policy_failure", 0.99
        status = STATUS_HOLD
    elif active_faults:
        likely_cause = active_faults[0][0]
        confidence = {
            "publisher_freeze": 0.97,
            "publisher_split_view": 0.99,
            "endpoint_partition": 0.96,
            "metadata_rollback": 0.99,
        }[likely_cause]
        status = STATUS_DEGRADED
    else:
        likely_cause, confidence, status = "healthy_endpoint_consensus", 1.0, STATUS_REHEARSED

    safest_action = {
        "healthy_endpoint_consensus": "Preserve the evidence and continue read-only verification.",
        "endpoint_partition": "Restore read-only reachability; do not lower the two-publisher threshold.",
        "publisher_freeze": "Refresh signed metadata and re-run expiry checks at an attested time.",
        "publisher_split_view": "Quarantine the divergent endpoint and reconcile publisher evidence.",
        "metadata_rollback": "Reject the older metadata and investigate publisher continuity.",
        "endpoint_governance_or_policy_failure": "Correct the inventory or evidence contract before retrying.",
    }[likely_cause]
    return {
        "schema": "truepanel.aegis-endpoint-partition-policy-result/v1",
        "status": status,
        "errors": sorted(set(errors)),
        "incident": {
            "likely_cause": likely_cause,
            "confidence": confidence,
            "supporting_evidence": evidence,
            "related_signal_count": len(evidence),
            "correlated_incident_count": 0 if likely_cause == "healthy_endpoint_consensus" else 1,
        },
        "fresh_matching_publishers": sorted(fresh_matches),
        "publisher_threshold": threshold,
        "quorum_satisfied": quorum,
        "safest_next_action": safest_action,
        "verification_path_rehearsed": not errors,
        "black_box_frame": {
            "privacy": "sanitized",
            "reference_time": reference_time,
            "incident_cause": likely_cause,
            "evidence_classifications": dict(Counter(item["classification"] for item in evidence)),
        },
        "production_trusted": False,
        "deployment_authority": False,
        "network_mutation_authority": False,
        "hardware_authority": False,
    }
