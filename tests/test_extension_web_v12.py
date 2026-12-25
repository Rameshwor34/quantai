"""Offline command planning UI scope and fail-closed export controls."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "apps/web/src"


def test_explicit_review_and_stale_plan_invalidation():
    page = (ROOT / "app/method/page.tsx").read_text(encoding="utf-8")
    component = (ROOT / "components/CommandPlanBuilder.tsx").read_text(encoding="utf-8")
    model = (ROOT / "lib/commandPlan.ts").read_text(encoding="utf-8")
    assert "<CommandPlanBuilder/>" in page and "<AggregateComparisonWorkbench/>" in page
    assert "setReviewed(null)" in component and "Review required before export" in component
    assert "{reviewed?" in component and "if(!reviewed)return" in component
    assert "Reviewed argument array (read-only)" in component
    assert 'role="status" aria-live="polite"' in component
    assert "never paste this JSON into a shell" in component
    assert "Reflect.ownKeys" in model and "Object.getOwnPropertyDescriptor" in model
    assert "quantai-command-plan-v1" in model and "placeholder_tokens" in model
    assert "No registered holdout access" in model
    assert "1998527d1c4b1c052e0b4d849ccc414181bbf239" in model
