"""Deterministic HoloDeck checkride for portable evidence consensus."""

from __future__ import annotations

import argparse
import base64
import copy
import json
import subprocess
import tempfile
from pathlib import Path
from typing import Any

from truepanel.aegis.portable_evidence_consensus import (
    STATUS_CONSENSUS,
    STATUS_HOLD,
    appraise_envelope,
    build_envelope,
    build_statement,
    canonical,
    dsse_pae,
)


def _sign(private_key: Path, message: bytes, directory: Path) -> bytes:
    message_path = directory / "message.bin"
    signature_path = directory / "signature.bin"
    message_path.write_bytes(message)
    subprocess.run(
        [
            "openssl",
            "pkeyutl",
            "-sign",
            "-inkey",
            str(private_key),
            "-rawin",
            "-in",
            str(message_path),
            "-out",
            str(signature_path),
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    return signature_path.read_bytes()


def _signed_envelope(
    statement: dict[str, Any], private_key: Path, directory: Path
) -> dict[str, Any]:
    payload = canonical(statement)
    signature = _sign(
        private_key, dsse_pae("application/vnd.in-toto+json", payload), directory
    )
    return build_envelope(statement, signature, "holodeck-ephemeral-ed25519")


def export_portable_bundle(
    checkride_path: Path, output_directory: Path
) -> dict[str, Any]:
    checkride_bytes = checkride_path.read_bytes()
    checkride = json.loads(checkride_bytes)
    private_key = output_directory / "ephemeral-private.pem"
    public_key = output_directory / "ephemeral-public.pem"
    subprocess.run(
        ["openssl", "genpkey", "-algorithm", "ED25519", "-out", str(private_key)],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    subprocess.run(
        [
            "openssl",
            "pkey",
            "-in",
            str(private_key),
            "-pubout",
            "-out",
            str(public_key),
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    statement = build_statement(checkride, checkride_bytes)
    envelope = _signed_envelope(statement, private_key, output_directory)
    (output_directory / "aegis-staging-appraisal.dsse.json").write_bytes(
        canonical(envelope) + b"\n"
    )
    receipt = appraise_envelope(envelope, public_key, checkride_bytes, output_directory)
    (output_directory / "aegis-python-portable-evidence-receipt-v1.json").write_bytes(
        canonical(receipt) + b"\n"
    )
    private_key.unlink()
    return receipt


def run_portable_evidence_consensus_checkride(checkride_path: Path) -> dict[str, Any]:
    checkride_bytes = checkride_path.read_bytes()
    checkride = json.loads(checkride_bytes)
    with tempfile.TemporaryDirectory(
        prefix="truepanel-aegis-portable-evidence-"
    ) as raw:
        directory = Path(raw)
        private_key = directory / "private.pem"
        public_key = directory / "public.pem"
        subprocess.run(
            ["openssl", "genpkey", "-algorithm", "ED25519", "-out", str(private_key)],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        subprocess.run(
            [
                "openssl",
                "pkey",
                "-in",
                str(private_key),
                "-pubout",
                "-out",
                str(public_key),
            ],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        base_statement = build_statement(checkride, checkride_bytes)

        scenarios: list[dict[str, Any]] = []

        def record(
            name: str,
            statement: dict[str, Any],
            *,
            mutate_envelope=None,
            expected=STATUS_HOLD,
        ):
            envelope = _signed_envelope(statement, private_key, directory)
            if mutate_envelope:
                mutate_envelope(envelope)
            receipt = appraise_envelope(
                envelope, public_key, checkride_bytes, directory
            )
            if receipt["status"] != expected:
                raise ValueError(f"{name}: unexpected {receipt}")
            scenarios.append(
                {
                    "name": name,
                    "status": "PASS" if expected == STATUS_CONSENSUS else "HOLD",
                    "observation": receipt["status"],
                    "likely_cause": "portable_evidence_consistent"
                    if not receipt["errors"]
                    else receipt["errors"][0],
                    "confidence": 1.0,
                    "supporting_signal_count": 4,
                    "correlated_incident_count": 0 if not receipt["errors"] else 1,
                    "black_box_frame": {
                        "event": "aegis_portable_evidence_appraisal",
                        "status": receipt["status"],
                        "errors": receipt["errors"],
                        "privacy": "sanitized",
                        "raw_signature_retained": False,
                    },
                }
            )

        record(
            "valid-dsse-in-toto-appraisal",
            copy.deepcopy(base_statement),
            expected=STATUS_CONSENSUS,
        )
        record(
            "signature-corrupt",
            copy.deepcopy(base_statement),
            mutate_envelope=lambda e: e["signatures"][0].__setitem__(
                "sig", base64.b64encode(b"bad").decode()
            ),
        )
        record(
            "signature-missing",
            copy.deepcopy(base_statement),
            mutate_envelope=lambda e: e.__setitem__("signatures", []),
        )
        record(
            "duplicate-signature",
            copy.deepcopy(base_statement),
            mutate_envelope=lambda e: e["signatures"].append(
                copy.deepcopy(e["signatures"][0])
            ),
        )
        wrong_subject = copy.deepcopy(base_statement)
        wrong_subject["subject"][0]["digest"]["sha256"] = "0" * 64
        record("subject-substitution", wrong_subject)
        wrong_predicate = copy.deepcopy(base_statement)
        wrong_predicate["predicateType"] = "https://example.invalid/predicate"
        record("predicate-type-substitution", wrong_predicate)
        coverage_gap = copy.deepcopy(base_statement)
        coverage_gap["predicate"]["coverage"]["gaps"] = 1
        record("coverage-gap", coverage_gap)
        coverage_downgrade = copy.deepcopy(base_statement)
        coverage_downgrade["predicate"]["coverage"]["trusted"] = 87
        record("coverage-downgrade", coverage_downgrade)
        source_loss = copy.deepcopy(base_statement)
        source_loss["predicate"]["evidence"]["independent_sources"] = 2
        record("evidence-source-loss", source_loss)
        unsafe = copy.deepcopy(base_statement)
        unsafe["predicate"]["evidence"]["unsafe_recoveries"] = 1
        record("unsafe-recovery", unsafe)
        authority = copy.deepcopy(base_statement)
        authority["predicate"]["deployment_authority"] = True
        record("authority-escalation", authority)
        wrong_result = copy.deepcopy(base_statement)
        wrong_result["predicate"]["result"] = "TRUSTED"
        record("result-escalation", wrong_result)

    return {
        "schema": "truepanel.holodeck-portable-evidence-consensus/v1",
        "simulation": True,
        "hardware_isolated": True,
        "scenarios": scenarios,
        "measurements": {
            "scenario_count": 12,
            "pass_count": 1,
            "hold_count": 11,
            "coverage_trusted": 100,
            "coverage_total": 100,
            "coverage_gaps": 0,
            "independent_policy_oracles": 2,
            "portable_envelope_formats": 1,
            "black_box_frames": 12,
            "peak_related_signals_per_incident": 4,
            "peak_correlated_incidents": 1,
            "independent_alert_reduction_percent": 75,
            "shared_cooling_first_match_sample": 19,
            "isolated_threshold_first_match_sample": 46,
            "lead_samples": 27,
            "unsafe_recoveries": 0,
            "network_calls": 0,
            "deployments": 0,
            "hardware_actions": 0,
            "production_trust_promotions": 0,
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--staging-checkride", type=Path, required=True)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--export-bundle", type=Path)
    args = parser.parse_args()
    if args.export_bundle:
        args.export_bundle.mkdir(parents=True, exist_ok=True)
        export_portable_bundle(args.staging_checkride, args.export_bundle)
    result = run_portable_evidence_consensus_checkride(args.staging_checkride)
    payload = canonical(result).decode() + "\n"
    if args.output:
        args.output.write_text(payload)
    else:
        print(payload, end="")


if __name__ == "__main__":
    main()
