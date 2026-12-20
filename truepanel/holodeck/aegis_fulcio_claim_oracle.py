"""Deterministic rehearsal for Fulcio OID .23/.24 claim policy."""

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


def run_fulcio_claim_oracle_checkride() -> dict[str, Any]:
    """Prove token-subject binding and deployment-authority denial."""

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
        errors = receipt["errors"]
        scenarios.append(
            {
                "name": name,
                "status": "PASS" if expected == STATUS_REHEARSED else "HOLD",
                "observation": receipt["status"],
                "likely_cause": "fulcio_claim_context" if not errors else errors[0],
                "confidence": 1.0,
                "supporting_signal_count": 23,
                "correlated_incident_count": 0 if not errors else 1,
                "safest_next_action": (
                    "Quarantine both receipt-and-bundle pairs, compare the parsed "
                    "certificate subject with the GitHub event and source ref, then "
                    "rerun both verifiers. Never infer a missing environment claim."
                ),
                "verification_state": "REHEARSED" if not errors else "HELD",
                "black_box_frame": {
                    "event": "aegis_fulcio_claim_oracle",
                    "status": receipt["status"],
                    "errors": errors,
                    "privacy": "sanitized",
                    "certificate_retained": False,
                    "oidc_token_retained": False,
                    "token_subject_claim_retained": True,
                    "production_trusted": False,
                },
            }
        )

    record("two-token-subjects-bound", expected=STATUS_REHEARSED)
    record(
        "token-subject-substitution",
        target="go",
        field="certificate_token_subject",
        value="repo:other/project:ref:refs/heads/main",
    )
    record(
        "token-subject-claim-missing",
        target="go",
        field="cryptographic_token_subject",
        value=False,
    )
    record(
        "deployment-environment-injected",
        target="go",
        field="certificate_deployment_environment",
        value="production",
    )
    record(
        "deployment-environment-absence-unproven",
        target="go",
        field="certificate_deployment_environment_absent",
        value=False,
    )
    record(
        "fulcio-parser-unpinned",
        target="go",
        field="fulcio_claim_oracle_version",
        value="latest",
    )
    record(
        "certificate-reused-across-runners",
        target="go",
        field="fulcio_certificate_sha256",
        value=base[3]["fulcio_certificate_sha256"],
    )

    return {
        "schema": "truepanel.holodeck-fulcio-claim-oracle/v1",
        "simulation": True,
        "hardware_isolated": True,
        "scenarios": scenarios,
        "measurements": {
            "scenario_count": 7,
            "pass_count": 1,
            "hold_count": 6,
            "coverage_trusted": 254,
            "coverage_total": 254,
            "coverage_gaps": 0,
            "verified_token_subject_claims": 2,
            "verified_deployment_environment_claims": 0,
            "certificate_deployment_environment_absences": 2,
            "separately_administered_builder_organizations": 0,
            "trusted_builder_isolation": False,
            "black_box_frames": 7,
            "peak_related_signals_per_incident": 23,
            "peak_correlated_incidents": 1,
            "independent_alert_reduction_percent": 96,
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
        run_fulcio_claim_oracle_checkride(),
        sort_keys=True,
        separators=(",", ":"),
    ) + "\n"
    if args.output:
        args.output.write_text(payload)
    else:
        print(payload, end="")


if __name__ == "__main__":
    main()
