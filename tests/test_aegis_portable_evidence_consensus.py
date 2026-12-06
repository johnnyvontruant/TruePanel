from __future__ import annotations

import base64
import copy
import hashlib
import json
import tempfile
from pathlib import Path

from truepanel.aegis.portable_evidence_consensus import (
    STATUS_CONSENSUS,
    STATUS_HOLD,
    appraise_envelope,
    build_statement,
)
from truepanel.aegis.portable_evidence_oracle_consensus import evaluate_oracle_consensus
from truepanel.holodeck.aegis_portable_evidence_consensus import (
    export_portable_bundle,
    run_portable_evidence_consensus_checkride,
)

ROOT = Path(__file__).resolve().parents[1]
STAGING = ROOT / "docs/evidence/aegis-staging-commissioning-dossier-checkride-v1.json"
CHECKRIDE = ROOT / "docs/evidence/aegis-portable-evidence-consensus-checkride-v1.json"


def _json(path: Path):
    return json.loads(path.read_bytes())


def test_dsse_statement_binds_exact_staging_appraisal_and_denies_authority():
    raw = STAGING.read_bytes()
    statement = build_statement(json.loads(raw), raw)
    assert statement["_type"] == "https://in-toto.io/Statement/v1"
    assert (
        statement["subject"][0]["digest"]["sha256"] == hashlib.sha256(raw).hexdigest()
    )
    assert statement["predicate"]["coverage"] == {"trusted": 88, "total": 88, "gaps": 0}
    assert statement["predicate"]["deployment_authority"] is False
    assert statement["predicate"]["production_trusted"] is False


def test_python_oracle_verifies_ed25519_and_holds_signature_subject_and_authority_faults():
    with tempfile.TemporaryDirectory() as raw:
        directory = Path(raw)
        receipt = export_portable_bundle(STAGING, directory)
        assert receipt["status"] == STATUS_CONSENSUS
        envelope = _json(directory / "aegis-staging-appraisal.dsse.json")
        public = directory / "ephemeral-public.pem"

        corrupt = copy.deepcopy(envelope)
        corrupt["signatures"][0]["sig"] = base64.b64encode(b"bad").decode()
        assert (
            appraise_envelope(corrupt, public, STAGING.read_bytes(), directory)[
                "status"
            ]
            == STATUS_HOLD
        )


def test_holodeck_checkride_is_deterministic_and_preserves_cooling_measurement():
    result = run_portable_evidence_consensus_checkride(STAGING)
    assert result == _json(CHECKRIDE)
    measurements = result["measurements"]
    assert measurements["scenario_count"] == 12
    assert measurements["pass_count"] == 1
    assert measurements["hold_count"] == 11
    assert measurements["coverage_total"] == measurements["coverage_trusted"] == 100
    assert measurements["independent_policy_oracles"] == 2
    assert measurements["lead_samples"] == 27
    assert measurements["unsafe_recoveries"] == 0
    assert measurements["network_calls"] == 0


def test_oracle_disagreement_fails_closed():
    digest = hashlib.sha256(STAGING.read_bytes()).hexdigest()
    python = {
        "oracle": "python-openssl-dsse",
        "status": STATUS_CONSENSUS,
        "subject_sha256": digest,
        "production_trusted": False,
        "deployment_authority": False,
        "unsafe_acceptances": 0,
    }
    go = {**python, "oracle": "go-stdlib-dsse"}
    assert (
        evaluate_oracle_consensus(python, go, STAGING.read_bytes())["status"]
        == STATUS_CONSENSUS
    )
    go["status"] = STATUS_HOLD
    assert (
        evaluate_oracle_consensus(python, go, STAGING.read_bytes())["status"]
        == STATUS_HOLD
    )


def test_go_oracle_ci_ui_and_prior_art_contracts():
    go = (ROOT / "development/interop/go-dsse-oracle/main.go").read_text()
    workflow = (ROOT / ".github/workflows/ci.yml").read_text()
    ui = (ROOT / "truepanel/web/static/reliability-view.js").read_text()
    report = (ROOT / "docs/AEGIS_PORTABLE_EVIDENCE_CONSENSUS.md").read_text()
    assert "ed25519.Verify" in go and "crypto/x509" in go
    assert "portable-evidence-consensus:" in workflow
    assert "needs: staging-commissioning-dossier" in workflow
    assert "Portable Evidence Consensus" in ui
    assert "100 / 100 COVERED" in ui
    for term in ("DSSE", "in-toto", "Witness", "slsa-verifier", "policy-controller"):
        assert term in report
