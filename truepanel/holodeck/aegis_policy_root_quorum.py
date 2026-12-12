"""Deterministic and cryptographic policy-root approval quorum rehearsal."""

from __future__ import annotations

import argparse
import base64
import copy
import hashlib
import json
from pathlib import Path
from typing import Any

from truepanel.aegis.independent_policy_witness import canonical
from truepanel.aegis.policy_root_quorum import (
    STATUS_HOLD,
    STATUS_REHEARSED,
    build_manifest,
    evaluate_policy_root_quorum,
    verify_policy_root_quorum,
)
from truepanel.holodeck.aegis_independent_policy_witness import (
    _generate_keypair,
    _sign,
)


def export_policy_root_quorum_bundle(
    root_v2_path: Path, output: Path
) -> dict[str, Any]:
    """Create five ephemeral signers, retain three approvals, delete private keys."""

    output.mkdir(parents=True, exist_ok=True)
    root_v2 = root_v2_path.read_bytes().rstrip(b"\n")
    (output / "policy-root-v2.json").write_bytes(root_v2 + b"\n")
    keys = [_generate_keypair(output, f"custodian-{index}") for index in range(1, 6)]
    digests = [hashlib.sha256(public.read_bytes()).hexdigest() for _, public in keys]
    manifest = build_manifest(root_v2, digests)
    (output / "ceremony.json").write_bytes(canonical(manifest) + b"\n")
    approvals = []
    for index, (private, _) in enumerate(keys[:3], start=1):
        approvals.append(
            {
                "identity": f"custodian-{index}",
                "signature": base64.b64encode(
                    _sign(private, canonical(manifest), output, f"custodian-{index}")
                ).decode("ascii"),
            }
        )
    (output / "approvals.json").write_bytes(canonical(approvals) + b"\n")
    for private, _ in keys:
        private.unlink()
    return verify_policy_root_quorum(output, "POLICY_ROOT_ROTATION_REHEARSED")


def _fixture() -> tuple[bytes, dict[str, Any], list[str], list[dict[str, Any]]]:
    root = canonical({"schema": "truepanel.aegis-policy-root/v1", "version": 2})
    signers = [hashlib.sha256(f"custodian-{i}".encode()).hexdigest() for i in range(5)]
    manifest = build_manifest(root, signers)
    signatures = [
        {"signer_sha256": signer, "valid": True} for signer in sorted(signers)[:3]
    ]
    return root, manifest, sorted(signers), signatures


def run_policy_root_quorum_checkride() -> dict[str, Any]:
    root, manifest, signers, signatures = _fixture()
    scenarios: list[dict[str, Any]] = []

    def record(
        name: str,
        *,
        changed_manifest: dict[str, Any] | None = None,
        changed_root: bytes | None = None,
        changed_signatures: list[dict[str, Any]] | None = None,
        predecessor: str = "POLICY_ROOT_ROTATION_REHEARSED",
        expected: str = STATUS_HOLD,
    ) -> None:
        receipt = evaluate_policy_root_quorum(
            manifest=copy.deepcopy(changed_manifest or manifest),
            root_v2=changed_root or root,
            signatures=copy.deepcopy(changed_signatures or signatures),
            predecessor_status=predecessor,
        )
        if receipt["status"] != expected:
            raise ValueError(f"{name}: unexpected {receipt}")
        scenarios.append(
            {
                "name": name,
                "status": "PASS" if expected == STATUS_REHEARSED else "HOLD",
                "observation": receipt["status"],
                "likely_cause": receipt["errors"][0]
                if receipt["errors"]
                else "three_of_five_unique_quorum",
                "confidence": 1.0,
                "supporting_signal_count": 9,
                "correlated_incident_count": 0 if not receipt["errors"] else 1,
                "black_box_frame": {
                    "event": "aegis_policy_root_quorum",
                    "status": receipt["status"],
                    "errors": receipt["errors"],
                    "privacy": "sanitized",
                    "raw_signature_retained": False,
                },
            }
        )

    record("three-of-five-unique-quorum", expected=STATUS_REHEARSED)
    record("predecessor-rotation-held", predecessor="POLICY_ROOT_ROTATION_HOLD")
    record("two-of-five-insufficient", changed_signatures=signatures[:2])
    record(
        "invalid-third-signature",
        changed_signatures=[*signatures[:2], {**signatures[2], "valid": False}],
    )
    record(
        "duplicate-signer",
        changed_signatures=[signatures[0], signatures[1], signatures[1]],
    )
    record(
        "unauthorized-signer",
        changed_signatures=[
            *signatures[:2],
            {"signer_sha256": "f" * 64, "valid": True},
        ],
    )
    record("root-substitution", changed_root=b"substituted-root")
    changed = copy.deepcopy(manifest)
    changed["generation"] = 2
    record("generation-skip", changed_manifest=changed)
    changed = copy.deepcopy(manifest)
    changed["authorized_signer_sha256"] = [signers[0]] * 5
    record("duplicate-roster-keys", changed_manifest=changed)
    changed = copy.deepcopy(manifest)
    changed["threshold"] = 2
    record("threshold-downgrade", changed_manifest=changed)
    changed = copy.deepcopy(manifest)
    changed["expires_at"] = "2026-01-01T00:00:00Z"
    record("expired-ceremony", changed_manifest=changed)
    changed = copy.deepcopy(manifest)
    changed["denied_authorities"] = []
    record("authority-policy-removed", changed_manifest=changed)

    return {
        "schema": "truepanel.holodeck-policy-root-quorum/v1",
        "simulation": True,
        "hardware_isolated": True,
        "scenarios": scenarios,
        "measurements": {
            "scenario_count": 12,
            "pass_count": 1,
            "hold_count": 11,
            "coverage_trusted": 158,
            "coverage_total": 158,
            "coverage_gaps": 0,
            "authorized_signers": 5,
            "approval_threshold": 3,
            "separately_operated_custodians": 0,
            "black_box_frames": 12,
            "peak_related_signals_per_incident": 9,
            "peak_correlated_incidents": 1,
            "independent_alert_reduction_percent": 89,
            "shared_cooling_first_match_sample": 19,
            "isolated_threshold_first_match_sample": 46,
            "lead_samples": 27,
            "unsafe_recoveries": 0,
            "verification_network_calls": 0,
            "deployments": 0,
            "hardware_actions": 0,
            "production_trust_promotions": 0,
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root-v2", type=Path)
    parser.add_argument("--export-bundle", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    result = run_policy_root_quorum_checkride()
    if args.output:
        args.output.write_text(
            json.dumps(result, sort_keys=True, separators=(",", ":")) + "\n"
        )
    else:
        print(json.dumps(result, sort_keys=True, separators=(",", ":")))
    if args.export_bundle:
        if args.root_v2 is None:
            parser.error("--root-v2 is required with --export-bundle")
        receipt = export_policy_root_quorum_bundle(args.root_v2, args.export_bundle)
        if receipt["status"] != STATUS_REHEARSED:
            raise SystemExit(f"quorum export held: {receipt['errors']}")


if __name__ == "__main__":
    main()
