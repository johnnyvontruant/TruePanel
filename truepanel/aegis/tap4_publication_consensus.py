"""Fail-closed policy over independently rooted TAP 4 publication repositories."""

from __future__ import annotations

import hashlib
from collections.abc import Mapping
from typing import Any, Final

STATUS_REHEARSED: Final = "TAP4_PUBLICATION_CONSENSUS_REHEARSED"
STATUS_HOLD: Final = "TAP4_PUBLICATION_CONSENSUS_HOLD"
TARGET_PATH: Final = "aegis/recovered-root-publication-evidence.json"
PUBLISHERS: Final = ("publisher-alpha", "publisher-bravo", "publisher-charlie")


def evaluate_tap4_publication_consensus(
    publication_evidence: bytes,
    fixture_receipt: Mapping[str, Any] | None,
    multirepo_receipt: Mapping[str, Any] | None,
) -> dict[str, Any]:
    """Require an independently rooted 2-of-3 TAP 4 rehearsal with no authority."""
    errors: list[str] = []
    fixture = dict(fixture_receipt or {})
    oracle = dict(multirepo_receipt or {})
    digest = hashlib.sha256(publication_evidence).hexdigest()
    expected_fixture = {
        "schema": "truepanel.aegis-tap4-fixture-oracle-receipt/v1",
        "oracle": "python-tuf",
        "oracle_version": "7.0.1",
        "publisher_ids": list(PUBLISHERS),
        "publisher_count": 3,
        "distinct_trust_roots": 3,
        "target_path": TARGET_PATH,
        "target_sha256": digest,
        "exact_target_bytes_verified": True,
        "divergent_minority_fixture": True,
        "network_calls": 0,
        "runtime_dependency": False,
        "production_trusted": False,
        "deployment_authority": False,
        "hardware_authority": False,
    }
    expected_oracle = {
        "schema": "truepanel.aegis-go-tuf-multirepo-oracle-receipt/v1",
        "oracle": "go-tuf-multirepo",
        "oracle_version": "2.4.2",
        "tap4_version": 1,
        "publisher_ids": list(PUBLISHERS),
        "publisher_count": 3,
        "distinct_trust_roots": 3,
        "threshold": 2,
        "matched_publishers": list(PUBLISHERS),
        "target_path": TARGET_PATH,
        "target_sha256": digest,
        "exact_target_verified": True,
        "availability_tolerance_verified": True,
        "minority_split_tolerance_verified": True,
        "insufficient_quorum_held": True,
        "duplicate_publisher_held": True,
        "unsafe_acceptances": 0,
        "network_calls": 0,
        "runtime_dependency": False,
        "production_trusted": False,
        "deployment_authority": False,
        "hardware_authority": False,
    }
    if fixture != expected_fixture:
        errors.append("Tap4FixtureReceiptMismatch")
    if oracle != expected_oracle:
        errors.append("Tap4MultirepoReceiptMismatch")
    if fixture.get("target_sha256") != oracle.get("target_sha256"):
        errors.append("Tap4TargetDigestDisagreement")
    if len(set(oracle.get("publisher_ids", ()))) != 3:
        errors.append("Tap4DistinctPublishersRequired")
    if oracle.get("threshold") != 2:
        errors.append("Tap4ThresholdPolicyMismatch")
    if oracle.get("distinct_trust_roots") != 3:
        errors.append("Tap4IndependentTrustRootsRequired")
    if oracle.get("unsafe_acceptances") != 0:
        errors.append("Tap4UnsafeAcceptance")
    if any(
        item.get(field) is not False
        for item in (fixture, oracle)
        for field in ("production_trusted", "deployment_authority", "hardware_authority")
    ):
        errors.append("Tap4AuthorityEscalation")
    return {
        "schema": "truepanel.aegis-tap4-publication-consensus/v1",
        "status": STATUS_HOLD if errors else STATUS_REHEARSED,
        "errors": sorted(set(errors)),
        "publisher_ids": list(PUBLISHERS),
        "publisher_count": 3,
        "publisher_threshold": 2,
        "publisher_failure_tolerance": 1,
        "distinct_trust_roots": 3 if not errors else 0,
        "target_path": TARGET_PATH,
        "target_sha256": digest,
        "agreement": not errors,
        "network_calls": 0,
        "runtime_dependencies_added": 0,
        "production_trusted": False,
        "deployment_authority": False,
        "hardware_authority": False,
    }
