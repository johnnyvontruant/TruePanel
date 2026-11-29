import copy
import hashlib
from pathlib import Path

from truepanel.aegis.recovery_root_publication_quorum import (
    STATUS_HOLD,
    build_publication_statement,
    canonical_bytes,
    evaluate_publication_quorum,
)
from truepanel.holodeck.aegis_recovery_root_publication_quorum import (
    run_recovery_root_publication_quorum_checkride,
)

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = (
    ROOT / "docs/evidence/aegis-recovery-root-publication-quorum-checkride-v1.json"
)


def test_checkride_is_deterministic_and_complete():
    result = run_recovery_root_publication_quorum_checkride(ROOT)
    assert result["measurements"]["scenario_count"] == 18
    assert result["measurements"]["pass_count"] == 3
    assert result["measurements"]["hold_count"] == 15
    assert result["measurements"]["coverage_total"] == 24
    assert result["measurements"]["coverage_gaps"] == 0
    assert result["measurements"]["lead_samples"] == 27
    assert result["measurements"]["split_view_acceptances"] == 0


def test_preserved_evidence_matches_replay():
    assert (
        EVIDENCE.read_bytes()
        == (
            __import__("json").dumps(
                run_recovery_root_publication_quorum_checkride(ROOT),
                sort_keys=True,
                separators=(",", ":"),
            )
            + "\n"
        ).encode()
    )


def test_exact_statement_is_content_bound():
    digest = hashlib.sha256(b"predecessor").hexdigest()
    statement = build_publication_statement(predecessor_evidence_sha256=digest)
    assert (
        statement["predicate"]["recovered_root_reference"]["recovered_root_version"]
        == 4
    )
    assert statement["predicate"]["publisher_threshold"] == 2
    assert len(canonical_bytes(statement)) > 100


def test_missing_receipts_hold():
    digest = hashlib.sha256(b"predecessor").hexdigest()
    statement = build_publication_statement(predecessor_evidence_sha256=digest)
    result = evaluate_publication_quorum(
        predecessor_evidence_sha256=digest,
        statement=statement,
        receipts=None,
        verifier=None,
    )
    assert result["status"] == STATUS_HOLD
    assert "RecoveryRootPublicationQuorumNotMet" in result["errors"]


def test_statement_authority_escalation_holds():
    digest = hashlib.sha256(b"predecessor").hexdigest()
    statement = build_publication_statement(predecessor_evidence_sha256=digest)
    changed = copy.deepcopy(statement)
    changed["predicate"]["network_authority"] = True
    result = evaluate_publication_quorum(
        predecessor_evidence_sha256=digest,
        statement=changed,
        receipts=[],
        verifier=None,
    )
    assert result["status"] == STATUS_HOLD
    assert "RecoveryRootPublicationAuthorityEscalation" in result["errors"]


def test_ci_mobile_and_prior_art_contracts():
    workflow = (ROOT / ".github/workflows/ci.yml").read_text()
    source = (ROOT / "truepanel/web/static/reliability-view.js").read_text()
    report = (ROOT / "docs/AEGIS_RECOVERY_ROOT_PUBLICATION_QUORUM.md").read_text()
    assert "needs: transparency-witness-custodian-recovery" in workflow
    assert "Recovered Root Publication" in source
    assert "2 / 3 EXACT-CONTENT QUORUM" in source
    assert "@media(max-width:760px)" in source
    assert "Prior-Art Field Report" in report
    assert "Sigsum" in report and "TUF" in report and "SCITT" in report
