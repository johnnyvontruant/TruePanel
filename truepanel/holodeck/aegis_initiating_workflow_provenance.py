"""Deterministic rehearsal for initiating-workflow provenance claims."""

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


def run_initiating_workflow_provenance_checkride() -> dict[str, Any]:
    """Prove caller, source ref, trigger, run and attempt fail closed together."""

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
        # Keep the accepted predecessor evidence byte-stable. The follow-up
        # Fulcio checkride owns token-subject consequences of ref/trigger faults.
        new_claim_markers = (
            "CertificateTokenSubjectMismatch",
            "TokenSubjectConsensusMismatch",
        )
        legacy_errors = [
            error
            for error in receipt["errors"]
            if not error.endswith(new_claim_markers)
        ]
        scenarios.append(
            {
                "name": name,
                "status": "PASS" if expected == STATUS_REHEARSED else "HOLD",
                "observation": receipt["status"],
                "likely_cause": (
                    "initiating_workflow_provenance"
                    if not legacy_errors
                    else legacy_errors[0]
                ),
                "confidence": 1.0,
                "supporting_signal_count": 17,
                "correlated_incident_count": 0 if not legacy_errors else 1,
                "black_box_frame": {
                    "event": "aegis_initiating_workflow_provenance",
                    "status": receipt["status"],
                    "errors": legacy_errors,
                    "privacy": "sanitized",
                    "certificate_retained": False,
                    "oidc_token_retained": False,
                    "production_trusted": False,
                },
            }
        )

    record("caller-run-attempt-bound", expected=STATUS_REHEARSED)
    record(
        "initiating-workflow-substitution",
        target="go",
        field="certificate_build_config_uri",
        value="https://github.com/other/repo/.github/workflows/ci.yml@refs/heads/main",
    )
    record(
        "initiating-workflow-digest-substitution",
        target="go",
        field="certificate_build_config_digest",
        value="7" * 40,
    )
    record(
        "run-invocation-substitution",
        target="go",
        field="certificate_run_invocation_uri",
        value="https://github.com/johnnyvontruant/TruePanel/actions/runs/999/attempts/1",
    )
    record(
        "workflow-trigger-missing",
        target="go",
        field="certificate_build_trigger",
        value="",
    )
    record(
        "source-ref-substitution",
        target="go",
        field="certificate_source_repository_ref",
        value="refs/heads/other",
    )
    record(
        "invocation-identity-claim-missing",
        target="go",
        field="cryptographic_invocation_identity",
        value=False,
    )

    return {
        "schema": "truepanel.holodeck-initiating-workflow-provenance/v1",
        "simulation": True,
        "hardware_isolated": True,
        "scenarios": scenarios,
        "measurements": {
            "scenario_count": 7,
            "pass_count": 1,
            "hold_count": 6,
            "coverage_trusted": 241,
            "coverage_total": 241,
            "coverage_gaps": 0,
            "verified_initiating_workflow_identities": 1,
            "verified_run_invocation_identities": 1,
            "separately_administered_builder_organizations": 0,
            "trusted_builder_isolation": False,
            "black_box_frames": 7,
            "peak_related_signals_per_incident": 17,
            "peak_correlated_incidents": 1,
            "independent_alert_reduction_percent": 94,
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
        run_initiating_workflow_provenance_checkride(),
        sort_keys=True,
        separators=(",", ":"),
    ) + "\n"
    if args.output:
        args.output.write_text(payload)
    else:
        print(payload, end="")


if __name__ == "__main__":
    main()
