"""Fail-closed adapter for the development-only python-tuf oracle receipt."""

from __future__ import annotations

import hashlib
from collections.abc import Mapping
from typing import Any, Final

SCHEMA: Final = "truepanel.aegis-tuf-client-oracle-receipt/v1"
ORACLE: Final = "python-tuf"
ORACLE_VERSION: Final = "7.0.1"
TARGET_PATH: Final = "aegis/recovered-root-publication-evidence.json"
STATUS_REHEARSED: Final = "TUF_CLIENT_INTEROPERABILITY_REHEARSED"
STATUS_HOLD: Final = "TUF_CLIENT_INTEROPERABILITY_HOLD"
HELD_FAULTS: Final = (
    "missing-target",
    "snapshot-substitution",
    "target-substitution",
    "wrong-bootstrap",
)


def evaluate_tuf_client_receipt(
    publication_evidence: bytes, receipt: Mapping[str, Any] | None
) -> dict[str, Any]:
    """Bind a pinned independent client verdict to exact predecessor bytes."""
    errors: list[str] = []
    expected_digest = hashlib.sha256(publication_evidence).hexdigest()
    if not isinstance(receipt, Mapping):
        receipt = {}
        errors.append("TufClientReceiptRequired")
    expected = {
        "schema": SCHEMA,
        "oracle": ORACLE,
        "oracle_version": ORACLE_VERSION,
        "target_path": TARGET_PATH,
        "target_sha256": expected_digest,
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
        "request_count": 5,
    }
    for key, value in expected.items():
        if receipt.get(key) != value:
            errors.append(f"TufClientReceipt{key.title().replace('_', '')}Mismatch")
    if set(receipt) != set(expected):
        errors.append("TufClientReceiptSchemaMismatch")
    return {
        "schema": "truepanel.aegis-tuf-client-interoperability/v1",
        "status": STATUS_HOLD if errors else STATUS_REHEARSED,
        "errors": sorted(set(errors)),
        "oracle": ORACLE,
        "oracle_version": ORACLE_VERSION,
        "target_sha256": expected_digest,
        "bootstrap_verified": not errors,
        "refresh_verified": not errors,
        "exact_target_bytes_verified": not errors,
        "held_faults": list(HELD_FAULTS) if not errors else [],
        "unsafe_acceptances": 0 if not errors else None,
        "network_calls": 0,
        "runtime_dependency": False,
        "production_trusted": False,
        "deployment_authority": False,
        "hardware_authority": False,
    }
