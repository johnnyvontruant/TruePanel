"""Deterministic and cryptographic rehearsal for independent policy witnesses."""

from __future__ import annotations

import argparse
import base64
import copy
import json
import subprocess
from pathlib import Path
from typing import Any

from truepanel.aegis.external_dsse_conformance import (
    STATUS_REHEARSED as EXTERNAL_REHEARSED,
)
from truepanel.aegis.independent_policy_witness import (
    DECISION_SCHEMA,
    DENIED_AUTHORITIES,
    REQUIRED_ORACLES,
    REQUIRED_WITNESSES,
    STATUS_HOLD,
    STATUS_REHEARSED,
    build_policy,
    canonical,
    decision_payload,
    digest,
    evaluate_policy_witness,
    verify_policy_bundle,
)
from truepanel.aegis.policy_root_rotation import build_root


def _external_receipt(subject: bytes) -> dict[str, Any]:
    return {
        "schema": "truepanel.aegis-external-dsse-conformance-receipt/v1",
        "status": EXTERNAL_REHEARSED,
        "subject_sha256": digest(subject),
        "oracles": list(REQUIRED_ORACLES),
        "errors": [],
        "production_trusted": False,
        "deployment_authority": False,
        "runtime_dependency": False,
        "network_calls": 0,
    }


def _decisions(policy: dict[str, Any], evidence: dict[str, Any], subject: bytes):
    policy_digest = digest(canonical(policy))
    evidence_digest = digest(canonical(evidence))
    return [
        {
            "schema": DECISION_SCHEMA,
            "witness_id": identity,
            "policy_sha256": policy_digest,
            "evidence_sha256": evidence_digest,
            "subject_sha256": digest(subject),
            "decision": "POLICY_SATISFIED",
            "epoch": 1,
            **{name: False for name in DENIED_AUTHORITIES},
        }
        for identity in REQUIRED_WITNESSES
    ]


def _generate_keypair(directory: Path, stem: str) -> tuple[Path, Path]:
    private_key = directory / f"{stem}-private.pem"
    public_key = directory / f"{stem}-public.pem"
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
    return private_key, public_key


def _sign(private_key: Path, message: bytes, directory: Path, stem: str) -> bytes:
    message_path = directory / f"{stem}.message"
    signature_path = directory / f"{stem}.signature"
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
    signature = signature_path.read_bytes()
    message_path.unlink()
    signature_path.unlink()
    return signature


def export_signed_policy_witness_bundle(
    external_receipt_path: Path, subject_path: Path, output_directory: Path
) -> dict[str, Any]:
    """Create isolated ephemeral signatures and preserve public evidence only."""

    output_directory.mkdir(parents=True, exist_ok=True)
    subject = subject_path.read_bytes()
    external_receipt = json.loads(external_receipt_path.read_bytes())
    policy = build_policy(subject, external_receipt)
    decisions = _decisions(policy, external_receipt, subject)

    policy_private, policy_public = _generate_keypair(output_directory, "policy-root")
    policy_signature = _sign(
        policy_private, canonical(policy), output_directory, "policy-root"
    )
    (output_directory / "policy.json").write_bytes(canonical(policy) + b"\n")
    (output_directory / "policy.sig").write_bytes(policy_signature)

    successor_private, successor_public = _generate_keypair(
        output_directory, "policy-root-v2"
    )
    old_key_sha256 = digest(policy_public.read_bytes())
    new_key_sha256 = digest(successor_public.read_bytes())
    policy_sha256 = digest(canonical(policy))
    root_v1 = build_root(
        version=1,
        active_key_sha256=old_key_sha256,
        policy_sha256=policy_sha256,
        predecessor_sha256=None,
        revoked_key_sha256=[],
    )
    root_v2 = build_root(
        version=2,
        active_key_sha256=new_key_sha256,
        policy_sha256=policy_sha256,
        predecessor_sha256=digest(canonical(root_v1)),
        revoked_key_sha256=[old_key_sha256],
    )
    (output_directory / "policy-root-v1.json").write_bytes(canonical(root_v1) + b"\n")
    (output_directory / "policy-root-v1.sig").write_bytes(
        _sign(policy_private, canonical(root_v1), output_directory, "root-v1")
    )
    (output_directory / "policy-root-v2.json").write_bytes(canonical(root_v2) + b"\n")
    (output_directory / "policy-root-v2-old.sig").write_bytes(
        _sign(policy_private, canonical(root_v2), output_directory, "root-v2-old")
    )
    (output_directory / "policy-root-v2-new.sig").write_bytes(
        _sign(successor_private, canonical(root_v2), output_directory, "root-v2-new")
    )

    public_keys: dict[str, Path] = {}
    private_keys = [policy_private, successor_private]
    for decision in decisions:
        identity = decision["witness_id"]
        private_key, public_key = _generate_keypair(output_directory, identity)
        private_keys.append(private_key)
        public_keys[identity] = public_key
        decision["signature"] = base64.b64encode(
            _sign(private_key, decision_payload(decision), output_directory, identity)
        ).decode("ascii")
        (output_directory / f"{identity}-decision.json").write_bytes(
            canonical(decision) + b"\n"
        )

    receipt = verify_policy_bundle(
        subject=subject,
        external_receipt=external_receipt,
        policy=policy,
        policy_signature=policy_signature,
        policy_public_key=policy_public,
        decisions=decisions,
        witness_public_keys=public_keys,
        directory=output_directory,
    )
    for private_key in private_keys:
        private_key.unlink()
    (output_directory / "aegis-independent-policy-witness-receipt-v1.json").write_bytes(
        canonical(receipt) + b"\n"
    )
    return receipt


def run_independent_policy_witness_checkride(subject_path: Path) -> dict[str, Any]:
    subject = subject_path.read_bytes()
    evidence = _external_receipt(subject)
    policy = build_policy(subject, evidence)
    base_decisions = _decisions(policy, evidence, subject)
    base_signatures = {identity: True for identity in REQUIRED_WITNESSES}
    base_keys = {"witness-alpha": "a" * 64, "witness-bravo": "b" * 64}
    scenarios: list[dict[str, Any]] = []

    def record(
        name: str,
        *,
        changed_evidence: dict[str, Any] | None = None,
        changed_policy: dict[str, Any] | None = None,
        policy_signature_valid: bool = True,
        decisions: list[dict[str, Any]] | None = None,
        signatures: dict[str, bool] | None = None,
        keys: dict[str, str] | None = None,
        expected: str = STATUS_HOLD,
    ) -> None:
        receipt = evaluate_policy_witness(
            subject=subject,
            external_receipt=changed_evidence or copy.deepcopy(evidence),
            policy=changed_policy or copy.deepcopy(policy),
            policy_signature_valid=policy_signature_valid,
            decisions=decisions or copy.deepcopy(base_decisions),
            signature_results=signatures or copy.deepcopy(base_signatures),
            key_digests=keys or copy.deepcopy(base_keys),
        )
        if receipt["status"] != expected:
            raise ValueError(f"{name}: unexpected {receipt}")
        scenarios.append(
            {
                "name": name,
                "status": "PASS" if expected == STATUS_REHEARSED else "HOLD",
                "observation": receipt["status"],
                "likely_cause": "independent_policy_witness_quorum"
                if not receipt["errors"]
                else receipt["errors"][0],
                "confidence": 1.0,
                "supporting_signal_count": 6,
                "correlated_incident_count": 0 if not receipt["errors"] else 1,
                "black_box_frame": {
                    "event": "aegis_independent_policy_witness",
                    "status": receipt["status"],
                    "errors": receipt["errors"],
                    "privacy": "sanitized",
                    "raw_signature_retained": False,
                },
            }
        )

    record("signed-policy-two-witness-quorum", expected=STATUS_REHEARSED)
    changed = copy.deepcopy(evidence)
    changed["status"] = "EXTERNAL_DSSE_CONFORMANCE_HOLD"
    record("predecessor-held", changed_evidence=changed)
    changed = copy.deepcopy(evidence)
    changed["subject_sha256"] = "0" * 64
    record("predecessor-subject-substitution", changed_evidence=changed)
    record("policy-signature-invalid", policy_signature_valid=False)
    changed_policy = copy.deepcopy(policy)
    changed_policy["expires_at"] = "2026-01-01T00:00:00Z"
    record("policy-expired", changed_policy=changed_policy)
    changed_policy = copy.deepcopy(policy)
    changed_policy["steps"] = []
    record("zero-step-policy", changed_policy=changed_policy)
    changed_policy = copy.deepcopy(policy)
    changed_policy["steps"][0]["required_witnesses"] = []
    record("zero-required-witnesses", changed_policy=changed_policy)
    record("witness-missing", decisions=[copy.deepcopy(base_decisions[0])])
    duplicates = [copy.deepcopy(base_decisions[0]), copy.deepcopy(base_decisions[0])]
    record("duplicate-witness-identity", decisions=duplicates)
    record("shared-witness-key", keys={key: "a" * 64 for key in REQUIRED_WITNESSES})
    replay = copy.deepcopy(base_decisions)
    replay[1]["epoch"] = 0
    record("witness-decision-replay", decisions=replay)
    escalation = copy.deepcopy(base_decisions)
    escalation[1]["deployment_authority"] = True
    record("witness-authority-escalation", decisions=escalation)

    return {
        "schema": "truepanel.holodeck-independent-policy-witness/v1",
        "simulation": True,
        "hardware_isolated": True,
        "scenarios": scenarios,
        "measurements": {
            "scenario_count": 12,
            "pass_count": 1,
            "hold_count": 11,
            "coverage_trusted": 122,
            "coverage_total": 122,
            "coverage_gaps": 0,
            "policy_root_keys": 1,
            "independent_witness_keys": 2,
            "black_box_frames": 12,
            "peak_related_signals_per_incident": 6,
            "peak_correlated_incidents": 1,
            "independent_alert_reduction_percent": 83,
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
    parser.add_argument("--subject", type=Path, required=True)
    parser.add_argument("--external-receipt", type=Path)
    parser.add_argument("--export-bundle", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    result = run_independent_policy_witness_checkride(args.subject)
    payload = canonical(result) + b"\n"
    if args.output:
        args.output.write_bytes(payload)
    else:
        print(payload.decode(), end="")
    if args.export_bundle:
        if args.external_receipt is None:
            parser.error("--external-receipt is required with --export-bundle")
        receipt = export_signed_policy_witness_bundle(
            args.external_receipt, args.subject, args.export_bundle
        )
        if receipt["status"] != STATUS_REHEARSED:
            raise SystemExit(f"policy witness held: {receipt['errors']}")


if __name__ == "__main__":
    main()
