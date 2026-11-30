import copy
import hashlib
import json
from pathlib import Path

from truepanel.aegis.tuf_client_interoperability import (
    STATUS_HOLD,
    STATUS_REHEARSED,
    evaluate_tuf_client_receipt,
)
from truepanel.holodeck.aegis_tuf_client_interoperability import (
    run_tuf_client_interoperability_checkride,
)

ROOT = Path(__file__).resolve().parents[1]
PUBLICATION = ROOT / "docs/evidence/aegis-recovery-root-publication-quorum-checkride-v1.json"
RECEIPT = ROOT / "docs/evidence/aegis-tuf-client-oracle-receipt-v1.json"


def test_exact_pinned_oracle_receipt_is_bound_to_publication_bytes():
    publication = PUBLICATION.read_bytes()
    receipt = json.loads(RECEIPT.read_bytes())
    result = evaluate_tuf_client_receipt(publication, receipt)
    assert result["status"] == STATUS_REHEARSED
    assert result["target_sha256"] == hashlib.sha256(publication).hexdigest()
    assert result["network_calls"] == 0
    assert result["runtime_dependency"] is False


def test_oracle_receipt_substitution_holds():
    publication = PUBLICATION.read_bytes()
    receipt = json.loads(RECEIPT.read_bytes())
    for field, value in (
        ("target_sha256", "0" * 64),
        ("oracle_version", "6.0.0"),
        ("unsafe_acceptances", 1),
        ("deployment_authority", True),
    ):
        changed = copy.deepcopy(receipt)
        changed[field] = value
        assert evaluate_tuf_client_receipt(publication, changed)["status"] == STATUS_HOLD


def test_holodeck_interoperability_evidence_is_deterministic():
    result = run_tuf_client_interoperability_checkride(ROOT)
    expected = json.loads(
        (ROOT / "docs/evidence/aegis-tuf-client-interoperability-checkride-v1.json").read_bytes()
    )
    assert result == expected
    assert result["measurements"]["coverage_gaps"] == 0
    assert result["measurements"]["unsafe_acceptances"] == 0
    assert result["measurements"]["lead_samples"] == 27


def test_ci_mobile_and_prior_art_contracts():
    workflow = (ROOT / ".github/workflows/ci.yml").read_text()
    source = (ROOT / "truepanel/web/static/reliability-view.js").read_text()
    report = (ROOT / "docs/AEGIS_TUF_CLIENT_INTEROPERABILITY.md").read_text()
    assert "needs: recovery-root-publication-quorum" in workflow
    assert '"tuf==7.0.1"' in workflow
    assert "Standard Client Verification" in source
    assert "31 / 31 COVERED" in source
    assert "@media(max-width:760px)" in source
    assert "Prior-Art Field Report" in report
    assert "python-tuf" in report and "Uptane" in report and "Notary" in report
