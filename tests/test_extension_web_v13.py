"""Offline public-byte audit is a bounded, privacy-safe, non-scientific check."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "apps/web/src"


def test_local_receipt_audit_ui_and_scope():
    component = (ROOT / "components/PublicReceiptAudit.tsx").read_text(encoding="utf-8")
    page = (ROOT / "app/method/page.tsx").read_text(encoding="utf-8")
    model = (ROOT / "lib/publicReceiptAudit.ts").read_text(encoding="utf-8")
    assert "<PublicReceiptAudit/>" in page
    assert "<CommandPlanBuilder/>" in page and "<AggregateComparisonWorkbench/>" in page
    assert "ticket!==generation.current" in component
    assert 'role="status" aria-live="polite"' in component
    assert "No original local filenames, mismatch hashes or raw bytes" in component
    assert "would not test for unexpected additional files" in component
    assert "file.size!==pin.bytes" in model and "globalThis.crypto?.subtle" in model
    assert "expected_sha256:p.sha256,status" in model
    assert "5367ddc96fd95b76ecd31f46a4b28f58689f6ded" in model
