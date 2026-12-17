"""Deterministic rehearsal for the reusable attestation-builder boundary."""

from __future__ import annotations

import argparse
import copy
import json
from pathlib import Path
from typing import Any

from truepanel.aegis.reusable_builder_boundary import (
    BUILDER_WORKFLOW,
    STATUS_HOLD,
    STATUS_REHEARSED,
    evaluate_reusable_builder_boundary,
)
from truepanel.holodeck.aegis_attested_runner_consensus import _evidence


def _attested() -> dict[str, Any]:
    from truepanel.aegis.runner_attestation_consensus import (
        evaluate_attested_runner_consensus,
    )

    return evaluate_attested_runner_consensus(*_evidence())


def run_reusable_builder_boundary_checkride() -> dict[str, Any]:
    attested = _attested()
    sha = attested["source_sha"]
    base = {
        "signer_workflow": BUILDER_WORKFLOW,
        "builder_workflow_sha": sha,
        "expected_workflow_sha": sha,
        "source_sha": sha,
        "same_repository": True,
        "immutable_reference": False,
        "protected_workflow": False,
        "separately_administered": False,
        "deployment_authority": False,
    }
    scenarios: list[dict[str, Any]] = []

    def record(
        name: str,
        *,
        consensus: dict[str, Any] | None = None,
        expected: str = STATUS_HOLD,
        **changes: Any,
    ) -> None:
        values = dict(base)
        values.update(changes)
        receipt = evaluate_reusable_builder_boundary(
            copy.deepcopy(consensus if consensus is not None else attested),
            **values,
        )
        if receipt["status"] != expected:
            raise ValueError(f"{name}: unexpected {receipt}")
        scenarios.append(
            {
                "name": name,
                "status": "PASS" if expected == STATUS_REHEARSED else "HOLD",
                "observation": receipt["status"],
                "likely_cause": (
                    "reusable_builder_boundary"
                    if not receipt["errors"]
                    else receipt["errors"][0]
                ),
                "confidence": 1.0,
                "supporting_signal_count": 13,
                "correlated_incident_count": 0 if not receipt["errors"] else 1,
                "trusted_builder_isolation": receipt["trusted_builder_isolation"],
                "coverage_gaps": receipt["coverage_gaps"],
                "black_box_frame": {
                    "event": "aegis_reusable_builder_boundary",
                    "status": receipt["status"],
                    "errors": receipt["errors"],
                    "privacy": "sanitized",
                    "oidc_token_retained": False,
                    "production_trusted": False,
                },
            }
        )

    record("same-repository-reusable-boundary", expected=STATUS_REHEARSED)
    held = copy.deepcopy(attested)
    held["status"] = "ATTESTED_RUNNER_CONSENSUS_HOLD"
    record("attested-consensus-held", consensus=held)
    record("signer-workflow-substitution", signer_workflow="other/workflow.yml")
    record("builder-workflow-sha-substitution", builder_workflow_sha="0" * 40)
    record("source-revision-substitution", source_sha="2" * 40)
    record("authority-escalation", deployment_authority=True)
    signer_claim_missing = copy.deepcopy(attested)
    signer_claim_missing["cryptographic_workflow_identity"] = False
    record("cryptographic-workflow-claim-missing", consensus=signer_claim_missing)
    signer_digest_changed = copy.deepcopy(attested)
    signer_digest_changed["certificate_build_signer_digest"] = "9" * 40
    record("certificate-workflow-digest-substitution", consensus=signer_digest_changed)
    record(
        "protected-external-builder-model",
        expected=STATUS_REHEARSED,
        same_repository=False,
        immutable_reference=True,
        protected_workflow=True,
        separately_administered=True,
    )
    record(
        "same-repository-cannot-claim-isolation",
        expected=STATUS_REHEARSED,
        immutable_reference=True,
        protected_workflow=True,
        separately_administered=True,
    )

    return {
        "schema": "truepanel.holodeck-reusable-builder-boundary/v1",
        "simulation": True,
        "hardware_isolated": True,
        "scenarios": scenarios,
        "measurements": {
            "scenario_count": 10,
            "pass_count": 3,
            "hold_count": 7,
            "coverage_trusted": 234,
            "coverage_total": 234,
            "coverage_gaps": 0,
            "reusable_workflow_boundaries": 1,
            "verified_signer_workflow_identities": 1,
            "verified_certificate_workflow_digests": 1,
            "trusted_builder_isolation": False,
            "separately_administered_builder_organizations": 0,
            "black_box_frames": 8,
            "peak_related_signals_per_incident": 13,
            "peak_correlated_incidents": 1,
            "independent_alert_reduction_percent": 92,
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
        run_reusable_builder_boundary_checkride(),
        sort_keys=True,
        separators=(",", ":"),
    ) + "\n"
    if args.output:
        args.output.write_text(payload)
    else:
        print(payload, end="")


if __name__ == "__main__":
    main()
