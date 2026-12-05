from __future__ import annotations

import copy
import json
from pathlib import Path

from truepanel.aegis.staging_commissioning_dossier import (
    STATUS_CANDIDATE,
    STATUS_HOLD,
    build_evidence_statement,
    evaluate_staging_commissioning_dossier,
)
from truepanel.holodeck.aegis_staging_commissioning_dossier import (
    REFERENCE_TIME,
    _ct_predicate,
    _replay_predicate,
    _revocation_predicate,
    run_staging_commissioning_dossier_checkride,
)

ROOT = Path(__file__).resolve().parents[1]
DOSSIER = ROOT / "docs/evidence/aegis-staging-commissioning-dossier-v1.json"
IDENTITY_MANIFEST = ROOT / "docs/evidence/aegis-endpoint-identity-manifest-v1.json"
IDENTITY_CHECKRIDE = ROOT / "docs/evidence/aegis-endpoint-identity-witness-checkride-v1.json"
CHECKRIDE = ROOT / "docs/evidence/aegis-staging-commissioning-dossier-checkride-v1.json"


def _json(path: Path) -> dict:
    return json.loads(path.read_bytes())


def _materials():
    dossier = _json(DOSSIER)
    predicates = {
        "CERTIFICATE_TRANSPARENCY": _ct_predicate(dossier),
        "CERTIFICATE_REVOCATION": _revocation_predicate(dossier),
        "READ_ONLY_REPLAY": _replay_predicate(dossier),
    }
    evidence = []
    for requirement in dossier["required_evidence"]:
        statement = build_evidence_statement(
            dossier, requirement, predicates[requirement["evidence_type"]]
        )
        evidence.append(
            {
                "evidence_type": requirement["evidence_type"],
                "statement": statement,
                "signature": f"fixture-{requirement['key_id']}",
            }
        )

    def signature_verifier(key_id: str, statement: bytes, signature: str) -> bool:
        return bool(statement) and signature in {
            "fixture-dossier",
            f"fixture-{key_id}",
        }

    def timestamp_verifier(bundle: bytes, token: bytes):
        return {
            "verified": bool(bundle) and token == b"timestamp-token",
            "profile": "RFC3161",
            "policy_oid": "1.3.6.1.4.1.55555.1",
            "gen_time_utc": REFERENCE_TIME,
            "hash_algorithm": "sha256",
        }

    return dossier, evidence, signature_verifier, timestamp_verifier


def _evaluate(**changes):
    dossier, evidence, signature_verifier, timestamp_verifier = _materials()
    return evaluate_staging_commissioning_dossier(
        changes.get("dossier", dossier),
        changes.get("manifest_bytes", IDENTITY_MANIFEST.read_bytes()),
        changes.get("checkride_bytes", IDENTITY_CHECKRIDE.read_bytes()),
        changes.get("dossier_signature", "fixture-dossier"),
        changes.get("evidence", evidence),
        changes.get("signature_verifier", signature_verifier),
        changes.get("timestamp_token", b"timestamp-token"),
        changes.get("timestamp_verifier", timestamp_verifier),
        now_utc=REFERENCE_TIME,
    )


def test_complete_import_is_only_a_staging_candidate_without_authority():
    result = _evaluate()
    assert result["status"] == STATUS_CANDIDATE
    assert result["staging_candidate"] is True
    assert result["dossier_signature_verified"] is True
    assert result["evidence_signatures_verified"] == 3
    assert result["certificate_transparency_verified"] is True
    assert result["certificate_revocation_verified"] is True
    assert result["read_only_replay_verified"] is True
    assert result["timestamp_verified"] is True
    assert result["incident"]["correlated_incident_count"] == 0
    assert result["production_trusted"] is False
    assert result["deployment_authority"] is False
    assert result["network_mutation_authority"] is False
    assert result["hardware_authority"] is False


def test_ct_revocation_replay_time_and_authority_faults_correlate_and_hold():
    dossier, evidence, _, _ = _materials()

    ct = copy.deepcopy(evidence)
    ct[0]["statement"]["predicate"]["entries"][0]["inclusion_path"][0] = "00" * 32
    result = _evaluate(evidence=ct)
    assert result["status"] == STATUS_HOLD
    assert result["incident"]["likely_cause"] == "certificate_transparency_failure"
    assert result["incident"]["correlated_incident_count"] == 1

    revoked = copy.deepcopy(evidence)
    revoked[1]["statement"]["predicate"]["entries"][0]["status"] = "REVOKED"
    assert _evaluate(evidence=revoked)["incident"]["likely_cause"] == "certificate_revocation_failure"

    replay = copy.deepcopy(evidence)
    replay[2]["statement"]["predicate"]["entries"][0]["network_mutations"] = 1
    assert _evaluate(evidence=replay)["incident"]["likely_cause"] == "read_only_replay_failure"

    assert _evaluate(timestamp_token=None)["incident"]["likely_cause"] == "commissioning_time_failure"

    escalated = copy.deepcopy(dossier)
    escalated["hardware_authority"] = True
    assert _evaluate(dossier=escalated)["incident"]["likely_cause"] == "staging_authority_escalation"


def test_reviewed_checkride_is_deterministic_and_preserves_cooling_measurement():
    result = run_staging_commissioning_dossier_checkride(
        dossier_path=DOSSIER,
        identity_manifest_path=IDENTITY_MANIFEST,
        identity_checkride_path=IDENTITY_CHECKRIDE,
    )
    assert result == _json(CHECKRIDE)
    measurements = result["measurements"]
    assert measurements["scenario_count"] == 18
    assert measurements["pass_count"] == 1
    assert measurements["hold_count"] == 17
    assert measurements["coverage_total"] == 88
    assert measurements["coverage_gaps"] == 0
    assert measurements["independent_alert_reduction_percent"] == 80
    assert measurements["black_box_frames"] == 18
    assert measurements["lead_samples"] == 27
    assert measurements["unsafe_recoveries"] == 0
    assert measurements["network_calls"] == 0


def test_mobile_ci_and_prior_art_contracts():
    source = (ROOT / "truepanel/web/static/reliability-view.js").read_text()
    workflow = (ROOT / ".github/workflows/ci.yml").read_text()
    report = (ROOT / "docs/AEGIS_STAGING_COMMISSIONING_DOSSIER.md").read_text()
    assert "Staging Commissioning Dossier" in source
    assert "3 EVIDENCE SOURCES · 5 CORRELATED SIGNALS" in source
    assert "88 / 88 COVERED" in source
    assert "@media(max-width:760px)" in source
    assert "staging-commissioning-dossier:" in workflow
    assert "needs: endpoint-identity-witness" in workflow
    for item in (
        "RATS",
        "in-toto",
        "Sigstore",
        "SCITT",
        "RFC 9162",
        "Open Policy Agent",
    ):
        assert item in report
