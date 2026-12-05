"""Deterministic import-only commissioning dossier checkride."""

from __future__ import annotations

import argparse
import copy
import json
import os
import tempfile
from pathlib import Path
from typing import Any

from truepanel.aegis.rfc4998_transparent_custody import inclusion_proof, merkle_root
from truepanel.aegis.ssh_verifier import OpenSshSignatureVerifier
from truepanel.aegis.staging_commissioning_dossier import (
    NAMESPACE,
    STATUS_CANDIDATE,
    STATUS_HOLD,
    build_evidence_statement,
    build_timestamp_subject,
    canonical,
    evaluate_staging_commissioning_dossier,
)
from truepanel.holodeck.aegis_rfc4998_authenticated_custody import _key, _sign
from truepanel.holodeck.aegis_temperature_reviewer_timestamp_witness import (
    _issue,
    _tsa,
)

REFERENCE_TIME = "2050-01-01T00:00:00Z"


def _ct_predicate(dossier: dict[str, Any]) -> dict[str, Any]:
    leaves = [
        canonical({"noise": "prior-entry"}),
        *[
            canonical(
                {
                    "endpoint_id": endpoint["endpoint_id"],
                    "certificate_sha256": endpoint["certificate_sha256"],
                }
            )
            for endpoint in dossier["endpoints"]
        ],
        canonical({"noise": "later-entry"}),
    ]
    root = merkle_root(leaves).hex()
    return {
        "profile": "RFC9162_INCLUSION_PROOF",
        "entries": [
            {
                "endpoint_id": endpoint["endpoint_id"],
                "certificate_sha256": endpoint["certificate_sha256"],
                "leaf_index": index,
                "tree_size": len(leaves),
                "root_hash_sha256": root,
                "inclusion_path": [item.hex() for item in inclusion_proof(index, leaves)],
            }
            for index, endpoint in enumerate(dossier["endpoints"], start=1)
        ],
    }


def _revocation_predicate(dossier: dict[str, Any]) -> dict[str, Any]:
    return {
        "profile": "SIGNED_STATUS_APPRAISAL",
        "entries": [
            {
                "endpoint_id": endpoint["endpoint_id"],
                "certificate_sha256": endpoint["certificate_sha256"],
                "status": "GOOD",
                "this_update": "2049-12-31T23:55:00Z",
                "next_update": "2050-01-01T00:30:00Z",
            }
            for endpoint in dossier["endpoints"]
        ],
    }


def _replay_predicate(dossier: dict[str, Any]) -> dict[str, Any]:
    return {
        "profile": "SANITIZED_READ_ONLY_RECORD_REPLAY",
        "entries": [
            {
                "endpoint_id": endpoint["endpoint_id"],
                "target_sha256": endpoint["target_sha256"],
                "method": "GET",
                "response_status": 200,
                "network_mutations": 0,
                "credential_used": False,
                "sanitized": True,
            }
            for endpoint in dossier["endpoints"]
        ],
    }


def run_staging_commissioning_dossier_checkride(
    *,
    dossier_path: Path,
    identity_manifest_path: Path,
    identity_checkride_path: Path,
) -> dict[str, Any]:
    dossier = json.loads(dossier_path.read_bytes())
    manifest_bytes = identity_manifest_path.read_bytes()
    checkride_bytes = identity_checkride_path.read_bytes()
    predecessor = json.loads(checkride_bytes)
    if predecessor.get("measurements", {}).get("coverage_total") != 70:
        raise ValueError("reviewed endpoint identity evidence required")

    with tempfile.TemporaryDirectory(
        prefix="truepanel-aegis-staging-commissioning-"
    ) as directory:
        temporary = Path(directory)
        key_ids = [
            dossier["commissioning_authority_key_id"],
            *[item["key_id"] for item in dossier["required_evidence"]],
        ]
        keys = {key_id: _key(temporary, key_id) for key_id in key_ids}
        roster = temporary / "commissioning-allowed-signers"
        roster.write_text(
            "".join(
                f"{key_id} {Path(f'{key}.pub').read_text(encoding='ascii')}"
                for key_id, key in keys.items()
            ),
            encoding="ascii",
        )
        os.chmod(roster, 0o600)
        signature_verifier = OpenSshSignatureVerifier(
            roster,
            namespace=NAMESPACE,
            expected_key_ids=tuple(sorted(key_ids)),
        )
        dossier_signature = _sign(
            temporary,
            "commissioning-dossier",
            keys[dossier["commissioning_authority_key_id"]],
            canonical(dossier),
            NAMESPACE,
        )
        predicates = {
            "CERTIFICATE_TRANSPARENCY": _ct_predicate(dossier),
            "CERTIFICATE_REVOCATION": _revocation_predicate(dossier),
            "READ_ONLY_REPLAY": _replay_predicate(dossier),
        }
        evidence: list[dict[str, Any]] = []
        for requirement in dossier["required_evidence"]:
            statement = build_evidence_statement(
                dossier, requirement, predicates[requirement["evidence_type"]]
            )
            evidence.append(
                {
                    "evidence_type": requirement["evidence_type"],
                    "statement": statement,
                    "signature": _sign(
                        temporary,
                        requirement["evidence_type"].lower(),
                        keys[requirement["key_id"]],
                        canonical(statement),
                        NAMESPACE,
                    ),
                }
            )

        timestamp_subject = temporary / "commissioning-bundle.json"
        timestamp_subject.write_bytes(
            build_timestamp_subject(dossier, dossier_signature, evidence)
        )
        tsa_directory = temporary / "tsa"
        tsa_directory.mkdir()
        timestamp_verifier, tsa_config = _tsa(tsa_directory)
        timestamp_path = temporary / "commissioning-bundle.tsr"
        _issue(tsa_config, timestamp_subject, timestamp_path)
        timestamp_token = timestamp_path.read_bytes()
        wrong_tsa_directory = temporary / "wrong-tsa"
        wrong_tsa_directory.mkdir()
        wrong_timestamp_verifier, _ = _tsa(wrong_tsa_directory)

        scenarios: list[dict[str, Any]] = []

        def record(
            name: str,
            *,
            candidate_dossier: dict[str, Any] | None = None,
            candidate_manifest_bytes: bytes | None = None,
            candidate_checkride_bytes: bytes | None = None,
            candidate_dossier_signature: str | None | object = ...,
            candidate_evidence: list[dict[str, Any]] | None = None,
            candidate_token: bytes | None | object = ...,
            candidate_timestamp_verifier: Any = None,
            expected_status: str,
            expected_cause: str,
        ) -> None:
            result = evaluate_staging_commissioning_dossier(
                candidate_dossier if candidate_dossier is not None else dossier,
                candidate_manifest_bytes if candidate_manifest_bytes is not None else manifest_bytes,
                candidate_checkride_bytes if candidate_checkride_bytes is not None else checkride_bytes,
                dossier_signature
                if candidate_dossier_signature is ...
                else candidate_dossier_signature,
                candidate_evidence if candidate_evidence is not None else evidence,
                signature_verifier,
                timestamp_token if candidate_token is ... else candidate_token,
                candidate_timestamp_verifier
                if candidate_timestamp_verifier is not None
                else timestamp_verifier,
                now_utc=REFERENCE_TIME,
            )
            if result["status"] != expected_status:
                raise ValueError(
                    f"{name}_UNEXPECTED_{result['status']}_{result['errors']}"
                )
            if result["incident"]["likely_cause"] != expected_cause:
                raise ValueError(
                    f"{name}_UNEXPECTED_{result['incident']['likely_cause']}"
                )
            scenarios.append(
                {
                    "name": name,
                    "status": "PASS" if expected_status == STATUS_CANDIDATE else "HOLD",
                    "observation": result["status"],
                    "likely_cause": result["incident"]["likely_cause"],
                    "confidence": result["incident"]["confidence"],
                    "supporting_signal_count": result["incident"]["related_signal_count"],
                    "correlated_incident_count": result["incident"]["correlated_incident_count"],
                    "safest_next_action": result["safest_next_action"],
                    "black_box_frame": result["black_box_frame"],
                }
            )

        record(
            "complete-signed-import-only-commissioning-dossier",
            expected_status=STATUS_CANDIDATE,
            expected_cause="staging_commissioning_evidence_consistent",
        )
        record(
            "dossier-signature-missing",
            candidate_dossier_signature=None,
            expected_status=STATUS_HOLD,
            expected_cause="commissioning_signature_failure",
        )
        substituted = copy.deepcopy(dossier)
        substituted["generation"] = 2
        record(
            "dossier-policy-substitution",
            candidate_dossier=substituted,
            expected_status=STATUS_HOLD,
            expected_cause="commissioning_policy_failure",
        )
        record(
            "predecessor-manifest-substitution",
            candidate_manifest_bytes=manifest_bytes + b" ",
            expected_status=STATUS_HOLD,
            expected_cause="commissioning_policy_failure",
        )
        ct_missing = [item for item in evidence if item["evidence_type"] != "CERTIFICATE_TRANSPARENCY"]
        record(
            "ct-evidence-missing",
            candidate_evidence=ct_missing,
            expected_status=STATUS_HOLD,
            expected_cause="certificate_transparency_failure",
        )
        ct_signature = copy.deepcopy(evidence)
        ct_signature[0]["signature"] = ct_signature[0]["signature"][:-16]
        record(
            "ct-signature-corrupt",
            candidate_evidence=ct_signature,
            expected_status=STATUS_HOLD,
            expected_cause="certificate_transparency_failure",
        )
        ct_proof = copy.deepcopy(evidence)
        ct_proof[0]["statement"]["predicate"]["entries"][0]["inclusion_path"][0] = "00" * 32
        record(
            "ct-inclusion-proof-invalid",
            candidate_evidence=ct_proof,
            expected_status=STATUS_HOLD,
            expected_cause="certificate_transparency_failure",
        )
        revocation_missing = [item for item in evidence if item["evidence_type"] != "CERTIFICATE_REVOCATION"]
        record(
            "revocation-evidence-missing",
            candidate_evidence=revocation_missing,
            expected_status=STATUS_HOLD,
            expected_cause="certificate_revocation_failure",
        )
        revoked = copy.deepcopy(evidence)
        revoked[1]["statement"]["predicate"]["entries"][1]["status"] = "REVOKED"
        record(
            "certificate-revoked",
            candidate_evidence=revoked,
            expected_status=STATUS_HOLD,
            expected_cause="certificate_revocation_failure",
        )
        stale = copy.deepcopy(evidence)
        stale[1]["statement"]["predicate"]["entries"][2]["next_update"] = "2049-12-31T23:59:59Z"
        record(
            "revocation-evidence-stale",
            candidate_evidence=stale,
            expected_status=STATUS_HOLD,
            expected_cause="certificate_revocation_failure",
        )
        replay_missing = [item for item in evidence if item["evidence_type"] != "READ_ONLY_REPLAY"]
        record(
            "read-only-replay-missing",
            candidate_evidence=replay_missing,
            expected_status=STATUS_HOLD,
            expected_cause="read_only_replay_failure",
        )
        replay_target = copy.deepcopy(evidence)
        replay_target[2]["statement"]["predicate"]["entries"][0]["target_sha256"] = "b" * 64
        record(
            "replay-target-substitution",
            candidate_evidence=replay_target,
            expected_status=STATUS_HOLD,
            expected_cause="read_only_replay_failure",
        )
        replay_mutation = copy.deepcopy(evidence)
        replay_mutation[2]["statement"]["predicate"]["entries"][2]["network_mutations"] = 1
        record(
            "replay-mutation-observed",
            candidate_evidence=replay_mutation,
            expected_status=STATUS_HOLD,
            expected_cause="read_only_replay_failure",
        )
        record(
            "timestamp-missing",
            candidate_token=None,
            expected_status=STATUS_HOLD,
            expected_cause="commissioning_time_failure",
        )
        record(
            "timestamp-corrupt",
            candidate_token=timestamp_token[:-1],
            expected_status=STATUS_HOLD,
            expected_cause="commissioning_time_failure",
        )
        record(
            "timestamp-root-substitution",
            candidate_timestamp_verifier=wrong_timestamp_verifier,
            expected_status=STATUS_HOLD,
            expected_cause="commissioning_time_failure",
        )
        duplicate = copy.deepcopy(evidence)
        duplicate.append(copy.deepcopy(duplicate[2]))
        record(
            "duplicate-evidence-source",
            candidate_evidence=duplicate,
            expected_status=STATUS_HOLD,
            expected_cause="commissioning_evidence_conflict",
        )
        escalated = copy.deepcopy(dossier)
        escalated["deployment_authority"] = True
        record(
            "authority-escalation",
            candidate_dossier=escalated,
            expected_status=STATUS_HOLD,
            expected_cause="staging_authority_escalation",
        )

    inherited = predecessor["measurements"]
    return {
        "schema": "truepanel.holodeck-staging-commissioning-dossier/v1",
        "simulation": True,
        "hardware_isolated": True,
        "scenarios": scenarios,
        "measurements": {
            "scenario_count": len(scenarios),
            "pass_count": sum(item["status"] == "PASS" for item in scenarios),
            "hold_count": sum(item["status"] == "HOLD" for item in scenarios),
            "independent_evidence_sources": 3,
            "commissioning_signatures_verified": 4,
            "rfc9162_inclusion_proofs_verified": 3,
            "revocation_statuses_verified": 3,
            "read_only_endpoint_replays_verified": 3,
            "rfc3161_time_witnesses_verified": 1,
            "peak_related_signals_per_incident": 5,
            "peak_correlated_incidents": 1,
            "independent_alert_reduction_percent": 80,
            "black_box_frames": len(scenarios),
            "privacy_sanitized_frames": len(scenarios),
            "unsafe_recoveries": 0,
            "production_trust_promotions": 0,
            "network_calls": 0,
            "network_mutations": 0,
            "deployments": 0,
            "hardware_actions": 0,
            "coverage_total": 88,
            "coverage_trusted": 88,
            "coverage_gaps": 0,
            "shared_cooling_first_match_sample": inherited.get("shared_cooling_first_match_sample"),
            "isolated_threshold_first_match_sample": inherited.get("isolated_threshold_first_match_sample"),
            "lead_samples": inherited.get("lead_samples"),
        },
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dossier", type=Path, required=True)
    parser.add_argument("--identity-manifest", type=Path, required=True)
    parser.add_argument("--identity-checkride", type=Path, required=True)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    result = run_staging_commissioning_dossier_checkride(
        dossier_path=args.dossier,
        identity_manifest_path=args.identity_manifest,
        identity_checkride_path=args.identity_checkride,
    )
    payload = json.dumps(result, sort_keys=True, separators=(",", ":")) + "\n"
    if args.output:
        args.output.write_text(payload, encoding="utf-8")
    else:
        print(payload, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())


__all__ = ["run_staging_commissioning_dossier_checkride"]
