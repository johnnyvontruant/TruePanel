"""Fail-closed consensus over two independently implemented TUF clients."""

from __future__ import annotations

import hashlib
from collections.abc import Mapping, Sequence
from typing import Any, Final

STATUS_REHEARSED: Final = "DUAL_TUF_CLIENT_CONSENSUS_REHEARSED"
STATUS_HOLD: Final = "DUAL_TUF_CLIENT_CONSENSUS_HOLD"
TARGET_PATH: Final = "aegis/recovered-root-publication-evidence.json"
HELD_FAULTS: Final = (
    "missing-target",
    "snapshot-substitution",
    "target-substitution",
    "wrong-bootstrap",
)
ORACLES: Final = {"python-tuf": "7.0.1", "go-tuf": "2.4.2"}


def evaluate_tuf_client_consensus(
    publication_evidence: bytes,
    receipts: Sequence[Mapping[str, Any]] | None,
) -> dict[str, Any]:
    """Require two exact, distinct client verdicts over one target digest."""
    errors: list[str] = []
    candidates = list(receipts or ())
    digest = hashlib.sha256(publication_evidence).hexdigest()
    if len(candidates) != 2:
        errors.append("TwoTufClientReceiptsRequired")
    by_oracle = {item.get("oracle"): item for item in candidates if isinstance(item, Mapping)}
    if set(by_oracle) != set(ORACLES):
        errors.append("DistinctTufClientImplementationsRequired")
    expected_common = {
        "target_path": TARGET_PATH,
        "target_sha256": digest,
        "bootstrap_verified": True,
        "refresh_verified": True,
        "exact_target_bytes_verified": True,
        "positive_scenarios": 1,
        "negative_scenarios": 4,
        "held_faults": list(HELD_FAULTS),
        "unsafe_acceptances": 0,
        "network_calls": 0,
        "runtime_dependency": False,
        "production_trusted": False,
        "deployment_authority": False,
        "hardware_authority": False,
    }
    schemas = {
        "python-tuf": "truepanel.aegis-tuf-client-oracle-receipt/v1",
        "go-tuf": "truepanel.aegis-go-tuf-client-oracle-receipt/v1",
    }
    for oracle, version in ORACLES.items():
        receipt = by_oracle.get(oracle, {})
        if receipt.get("schema") != schemas[oracle]:
            errors.append(f"{oracle}ReceiptSchemaMismatch")
        if receipt.get("oracle_version") != version:
            errors.append(f"{oracle}VersionMismatch")
        for key, value in expected_common.items():
            if receipt.get(key) != value:
                errors.append(f"{oracle}{key.title().replace('_', '')}Mismatch")
        if set(receipt) != {"schema", "oracle", "oracle_version", "request_count", *expected_common}:
            errors.append(f"{oracle}ReceiptFieldsMismatch")
        if not isinstance(receipt.get("request_count"), int) or receipt.get("request_count", 0) < 4:
            errors.append(f"{oracle}RequestCountInvalid")
    return {
        "schema": "truepanel.aegis-dual-tuf-client-consensus/v1",
        "status": STATUS_HOLD if errors else STATUS_REHEARSED,
        "errors": sorted(set(errors)),
        "oracles": dict(ORACLES),
        "target_path": TARGET_PATH,
        "target_sha256": digest,
        "agreement": not errors,
        "held_faults": list(HELD_FAULTS) if not errors else [],
        "unsafe_acceptances": 0 if not errors else None,
        "network_calls": 0,
        "runtime_dependencies_added": 0,
        "production_trusted": False,
        "deployment_authority": False,
        "hardware_authority": False,
    }
