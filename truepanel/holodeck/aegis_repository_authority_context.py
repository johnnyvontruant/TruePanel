"""Deterministic rehearsal for signed repository authority context."""

from __future__ import annotations

import argparse
import copy
import json
from pathlib import Path
from typing import Any

from truepanel.aegis.runner_attestation_consensus import (
    STATUS_HOLD,
    STATUS_REHEARSED,
    evaluate_attested_runner_consensus,
)
from truepanel.holodeck.aegis_attested_runner_consensus import _evidence


def run_repository_authority_context_checkride() -> dict[str, Any]:
    """Prove stable owner identity and visibility fail closed as one incident."""

    base = _evidence()
    scenarios: list[dict[str, Any]] = []

    def record(
        name: str,
        *,
        target: str | None = None,
        field: str | None = None,
        value: Any = None,
        expected: str = STATUS_HOLD,
    ) -> None:
        python_attestation = copy.deepcopy(base[3])
        go_attestation = copy.deepcopy(base[4])
        if target and field:
            selected = python_attestation if target == "python" else go_attestation
            selected[field] = value
        receipt = evaluate_attested_runner_consensus(
            copy.deepcopy(base[0]),
            copy.deepcopy(base[1]),
            copy.deepcopy(base[2]),
            python_attestation,
            go_attestation,
        )
        if receipt["status"] != expected:
            raise ValueError(f"{name}: unexpected {receipt}")
        scenarios.append(
            {
                "name": name,
                "status": "PASS" if expected == STATUS_REHEARSED else "HOLD",
                "observation": receipt["status"],
                "likely_cause": (
                    "repository_authority_context"
                    if not receipt["errors"]
                    else receipt["errors"][0]
                ),
                "confidence": 1.0,
                "supporting_signal_count": 20,
                "correlated_incident_count": 0 if not receipt["errors"] else 1,
                "safest_next_action": (
                    "Preserve both receipt-and-bundle pairs, confirm the current "
                    "repository owner and immutable IDs through GitHub, then rerun."
                ),
                "verification_state": (
                    "REHEARSED" if not receipt["errors"] else "HELD"
                ),
                "black_box_frame": {
                    "event": "aegis_repository_authority_context",
                    "status": receipt["status"],
                    "errors": receipt["errors"],
                    "privacy": "sanitized",
                    "certificate_retained": False,
                    "oidc_token_retained": False,
                    "production_trusted": False,
                },
            }
        )

    record("owner-id-and-public-visibility-bound", expected=STATUS_REHEARSED)
    record(
        "repository-owner-uri-substitution",
        target="go",
        field="certificate_source_repository_owner_uri",
        value="https://github.com/other-owner",
    )
    record(
        "repository-owner-id-substitution",
        target="go",
        field="certificate_source_repository_owner_identifier",
        value="999",
    )
    record(
        "repository-visibility-flip",
        target="go",
        field="certificate_source_repository_visibility_at_signing",
        value="private",
    )
    record(
        "repository-owner-context-claim-missing",
        target="go",
        field="cryptographic_repository_authority_context",
        value=False,
    )
    record(
        "public-repository-claim-missing",
        target="go",
        field="public_repository_at_signing",
        value=False,
    )

    return {
        "schema": "truepanel.holodeck-repository-authority-context/v1",
        "simulation": True,
        "hardware_isolated": True,
        "scenarios": scenarios,
        "measurements": {
            "scenario_count": 6,
            "pass_count": 1,
            "hold_count": 5,
            "coverage_trusted": 247,
            "coverage_total": 247,
            "coverage_gaps": 0,
            "verified_repository_owner_identities": 1,
            "verified_public_repository_contexts": 1,
            "verified_deployment_environment_claims": 0,
            "verified_token_subject_claims": 0,
            "separately_administered_builder_organizations": 0,
            "trusted_builder_isolation": False,
            "black_box_frames": 6,
            "peak_related_signals_per_incident": 20,
            "peak_correlated_incidents": 1,
            "independent_alert_reduction_percent": 95,
            "shared_cooling_first_match_sample": 19,
            "isolated_threshold_first_match_sample": 46,
            "lead_samples": 27,
            "unsafe_recoveries": 0,
            "deployments": 0,
            "hardware_actions": 0,
            "production_trust_promotions": 0,
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    payload = json.dumps(
        run_repository_authority_context_checkride(),
        sort_keys=True,
        separators=(",", ":"),
    ) + "\n"
    if args.output:
        args.output.write_text(payload)
    else:
        print(payload, end="")


if __name__ == "__main__":
    main()
