from __future__ import annotations

import copy
import json
from pathlib import Path

from truepanel.aegis.tuf_client_consensus import (
    STATUS_HOLD,
    STATUS_REHEARSED,
    evaluate_tuf_client_consensus,
)
from truepanel.holodeck.aegis_tuf_client_consensus import (
    run_tuf_client_consensus_checkride,
)

ROOT = Path(__file__).resolve().parents[1]
PUBLICATION = ROOT / "docs/evidence/aegis-recovery-root-publication-quorum-checkride-v1.json"
PYTHON_RECEIPT = ROOT / "docs/evidence/aegis-tuf-client-oracle-receipt-v1.json"
GO_RECEIPT = ROOT / "docs/evidence/aegis-go-tuf-client-oracle-receipt-v1.json"
CHECKRIDE = ROOT / "docs/evidence/aegis-dual-tuf-client-consensus-checkride-v1.json"


def _receipts():
    return [json.loads(path.read_bytes()) for path in (PYTHON_RECEIPT, GO_RECEIPT)]


def test_exact_dual_client_receipts_rehearse_consensus():
    result = evaluate_tuf_client_consensus(PUBLICATION.read_bytes(), _receipts())
    assert result["status"] == STATUS_REHEARSED
    assert result["agreement"] is True
    assert result["oracles"] == {"python-tuf": "7.0.1", "go-tuf": "2.4.2"}
    assert result["network_calls"] == 0
    assert result["runtime_dependencies_added"] == 0
    assert result["deployment_authority"] is False
    assert result["hardware_authority"] is False


def test_consensus_holds_client_disagreement_and_duplicate_implementation():
    changed = _receipts()
    changed[1]["target_sha256"] = "0" * 64
    assert evaluate_tuf_client_consensus(PUBLICATION.read_bytes(), changed)["status"] == STATUS_HOLD
    duplicate = _receipts()
    duplicate[1] = copy.deepcopy(duplicate[0])
    assert evaluate_tuf_client_consensus(PUBLICATION.read_bytes(), duplicate)["status"] == STATUS_HOLD


def test_reviewed_checkride_is_deterministic_and_fail_closed():
    result = run_tuf_client_consensus_checkride(
        publication_evidence_path=PUBLICATION,
        python_receipt_path=PYTHON_RECEIPT,
        go_receipt_path=GO_RECEIPT,
    )
    assert result == json.loads(CHECKRIDE.read_bytes())
    assert result["measurements"]["scenario_count"] == 8
    assert result["measurements"]["pass_count"] == 1
    assert result["measurements"]["hold_count"] == 7
    assert result["measurements"]["client_disagreements_accepted"] == 0
    assert result["measurements"]["coverage_total"] == 38
    assert result["measurements"]["coverage_gaps"] == 0
    assert result["measurements"]["lead_samples"] == 27


def test_go_oracle_is_pinned_offline_and_development_only():
    source = (ROOT / "development/interop/go-tuf-client/main.go").read_text()
    module = (ROOT / "development/interop/go-tuf-client/go.mod").read_text()
    pyproject = (ROOT / "pyproject.toml").read_text()
    assert "github.com/theupdateframework/go-tuf/v2 v2.4.2" in module
    assert "cfg.Fetcher = fetcher" in source
    assert 'NetworkCalls:0' in source
    assert "go-tuf" not in pyproject


def test_python_oracle_exports_the_same_ephemeral_fixture_for_go_tuf():
    source = (ROOT / "development/interop/tuf_client_oracle.py").read_text()
    assert "def export_repository" in source
    assert 'parser.add_argument("--export-repository"' in source


def test_reliability_view_exposes_mobile_dual_client_state():
    source = (ROOT / "truepanel/web/static/reliability-view.js").read_text()
    assert "Dual Client Consensus" in source
    assert "python-tuf 7.0.1 + go-tuf 2.4.2" in source
    assert "38 / 38 COVERED" in source
    assert "client disagreement" in source
