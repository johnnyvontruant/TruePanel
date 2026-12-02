from __future__ import annotations

import copy
import json
from pathlib import Path

from truepanel.aegis.tap4_publication_consensus import (
    STATUS_HOLD,
    STATUS_REHEARSED,
    evaluate_tap4_publication_consensus,
)
from truepanel.holodeck.aegis_tap4_publication_consensus import (
    run_tap4_publication_consensus_checkride,
)

ROOT = Path(__file__).resolve().parents[1]
PUBLICATION = ROOT / "docs/evidence/aegis-recovery-root-publication-quorum-checkride-v1.json"
FIXTURE = ROOT / "docs/evidence/aegis-tap4-fixture-oracle-receipt-v1.json"
MULTIREPO = ROOT / "docs/evidence/aegis-go-tuf-multirepo-oracle-receipt-v1.json"
CHECKRIDE = ROOT / "docs/evidence/aegis-tap4-publication-consensus-checkride-v1.json"


def _receipt(path: Path) -> dict[str, object]:
    return json.loads(path.read_bytes())


def test_exact_independent_tap4_consensus_is_rehearsed():
    result = evaluate_tap4_publication_consensus(
        PUBLICATION.read_bytes(), _receipt(FIXTURE), _receipt(MULTIREPO)
    )
    assert result["status"] == STATUS_REHEARSED
    assert result["publisher_threshold"] == 2
    assert result["publisher_failure_tolerance"] == 1
    assert result["distinct_trust_roots"] == 3
    assert result["network_calls"] == 0
    assert result["deployment_authority"] is False


def test_threshold_downgrade_and_shared_root_hold():
    fixture = _receipt(FIXTURE)
    oracle = _receipt(MULTIREPO)
    downgraded = copy.deepcopy(oracle)
    downgraded["threshold"] = 1
    assert (
        evaluate_tap4_publication_consensus(
            PUBLICATION.read_bytes(), fixture, downgraded
        )["status"]
        == STATUS_HOLD
    )
    shared = copy.deepcopy(oracle)
    shared["distinct_trust_roots"] = 1
    assert (
        evaluate_tap4_publication_consensus(PUBLICATION.read_bytes(), fixture, shared)[
            "status"
        ]
        == STATUS_HOLD
    )


def test_reviewed_checkride_is_deterministic_and_fail_closed():
    result = run_tap4_publication_consensus_checkride(
        publication_evidence_path=PUBLICATION,
        fixture_receipt_path=FIXTURE,
        multirepo_receipt_path=MULTIREPO,
    )
    assert result == json.loads(CHECKRIDE.read_bytes())
    assert result["measurements"]["scenario_count"] == 10
    assert result["measurements"]["pass_count"] == 2
    assert result["measurements"]["hold_count"] == 8
    assert result["measurements"]["split_views_accepted"] == 0
    assert result["measurements"]["coverage_total"] == 46
    assert result["measurements"]["coverage_gaps"] == 0
    assert result["measurements"]["lead_samples"] == 27


def test_upstream_tap4_is_pinned_offline_and_development_only():
    source = (ROOT / "development/interop/go-tuf-multirepo/main.go").read_text()
    module = (ROOT / "development/interop/go-tuf-multirepo/go.mod").read_text()
    notice = (
        ROOT / "development/interop/go-tuf-multirepo/THIRD_PARTY_NOTICES.md"
    ).read_text()
    pyproject = (ROOT / "pyproject.toml").read_text()
    assert "github.com/theupdateframework/go-tuf/v2 v2.4.2" in module
    assert "metadata/multirepo" in source
    assert "TAP 4" in notice and "Apache License 2.0" in notice
    assert "go-tuf" not in pyproject


def test_fixture_has_three_independent_roots_and_split_minority():
    source = (ROOT / "development/interop/tap4_fixture_oracle.py").read_text()
    assert 'PUBLISHERS = ("publisher-alpha", "publisher-bravo", "publisher-charlie")' in source
    assert "IndependentTrustRootsRequired" in source
    assert "publisher-charlie-split" in source


def test_mobile_reliability_view_exposes_tap4_state():
    source = (ROOT / "truepanel/web/static/reliability-view.js").read_text()
    assert "TAP 4 Publication Consensus" in source
    assert "2 / 3 INDEPENDENT ROOTS" in source
    assert "46 / 46 COVERED" in source
    assert "publisher split" in source
    assert "@media(max-width:760px)" in source
