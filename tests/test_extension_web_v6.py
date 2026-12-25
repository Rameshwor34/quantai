"""Static wiring and evidentiary claims for the research presentation."""
from pathlib import Path

SRC = Path(__file__).resolve().parents[1] / "apps/web/src"


def test_research_audit_present_and_historical_notice_retained():
    for page in ("app/method/page.tsx", "app/evidence/page.tsx"):
        assert "<ResearchAudit/>" in (SRC / page).read_text(encoding="utf-8")
    method = (SRC / "app/method/page.tsx").read_text(encoding="utf-8")
    evidence = (SRC / "app/evidence/page.tsx").read_text(encoding="utf-8")
    assert "Historical frozen-holdout snapshot" in method
    assert "M120 reopened the synthetic equities holdout" in method
    assert "historical real-data aggregates predate milestones M01-M40" in evidence
    assert "not validation of the latest implementation" in evidence


def test_filter_and_details_use_native_accessible_controls():
    source = (SRC / "components/ResearchAudit.tsx").read_text(encoding="utf-8")
    assert 'label="Evidence class"' in source
    assert 'role="status" aria-live="polite"' in source
    assert 'data-evidence-class={entry.category}' in source
    assert "<details" in source and "<summary" in source
    assert 'scope="col"' in source and 'scope="row"' in source
    assert 'className="overflow-x-auto"' in source


def test_evidence_links_and_local_copy_or_download():
    source = (SRC / "components/ResearchAudit.tsx").read_text(encoding="utf-8")
    assert 'href={auditUrl(path)}' in source
    assert 'rel="noopener noreferrer"' in source
    assert "URL.createObjectURL" in source and "URL.revokeObjectURL" in source
    assert "navigator.clipboard.writeText(plan)" in source
    assert "textarea readOnly value={plan}" in source
    assert "none execute in the browser" in source


def test_claims_keep_classes_and_commercial_restrictions_separate():
    source = (SRC / "lib/evidenceAudit.ts").read_text(encoding="utf-8")
    assert 'category:"corrected_synthetic"' in source
    assert 'category:"bounded_real_graph"' in source
    assert 'category:"historical"' in source
    assert 'category:"prospective"' in source
    assert "Not an untouched or real-world holdout" in source
    assert "Unknown reviews cannot establish true-positive yield" in source
    assert "CC BY-NC 4.0" in source and "CC BY-NC-ND 4.0" in source
