"""Offline, generated-only, six-workflow onboarding pilot.

Fixed source paths and pins are compiled into this version. No customer
inputs, shell commands, market connections, credentials or actual orders.
The manifest is published last after native local replay and file readback;
an interrupted partial directory is preserved, not auto-deleted or resumed.
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import re
import stat
from dataclasses import dataclass
from pathlib import Path

from quantai.multicurrency.intake import receipt_bytes as portfolio_receipt
from quantai.multicurrency.replay import load_fixture as valuation_fixture
from quantai.multicurrency.replay import receipt_bytes as valuation_receipt
from quantai.paper.journal import _checked_local_path, read_bounded
from quantai.paper.model import canonical, strict_json
from quantai.paper.replay import load_fixture as paper_fixture
from quantai.paper.replay import receipt_bytes as paper_receipt
from quantai.quote_stream.replay import load_fixture as quote_fixture
from quantai.quote_stream.replay import receipt_bytes as quote_receipt
from quantai.research.external_forecast_validation import receipt_bytes as forecast_receipt
from quantai.research.external_strategy_validation import receipt_bytes as strategy_receipt
from quantai.research.external_strategy_validation import write_receipt

ROOT = Path(__file__).absolute().parents[3]
SCHEMA = "quantai-generated-commercial-onboarding-v1"
MANIFEST = "pilot-manifest.json"
MAX_RECEIPT_BYTES = 256 * 1024
MAX_MANIFEST_BYTES = 64 * 1024
MAX_SOURCE_BYTES = 4 * 1024 * 1024
NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}\Z")
DIGEST = re.compile(r"[0-9a-f]{64}\Z")
DEVICE = re.compile(r"(?:CON|PRN|AUX|NUL|COM[0-9]|LPT[0-9])\Z", re.I)
DEMO_LITERAL = re.compile(r'export const DEMO_CSV = ("(?:[^"\\]|\\.)*");')
AUTHORIZATION = {
    "commercial_release": False,
    "market_or_model_performance": False,
    "actual_orders": False,
    "portfolio_valuation_clearance": False,
    "data_redistribution": False,
    "customer_savings_or_revenue": False,
    "security_clearance": False,
}
LIMITATIONS = (
    "All six demonstrations use fixed generated public fixtures only; no actual user input is read.",
    "Descriptive return and forecast arithmetic, offline paper events, exact valuation, local intake and quote normalization do not establish real trading or predictive performance.",
    "Native receipts are aggregate only, but may contain synthetic monetary values, dates, and source labels. Keep customer receipts private in independent workflows.",
    "Receipt types have incompatible count units; never sum or rank their observations as comparable evidence.",
    "Four exact arithmetic witnesses require pinned byte equality. Two floating-point witnesses require bounded numerical oracle checks; recorded reference-byte comparison is disclosed, not a portable libm guarantee.",
    "Verification proves local exact recomposition from pinned generated fixtures and inventory, not external authenticity, security review, commercial rights, paid-customer demand or operational readiness.",
    "No measured user savings, time-to-value claims, pricing, revenue, actual orders, credentials or market connections. Output directory is local and not automatically published.",
)


@dataclass(frozen=True, slots=True)
class Demo:
    name: str
    source: str
    input_sha256: str
    receipt_schema: str
    digest_field: str
    reference_sha256: str
    exact_reference_required: bool
    classification: str

    @property
    def receipt_name(self) -> str:
        return self.name + "-receipt.json"


DEMOS = (
    Demo("strategy", "apps/web/src/lib/externalStrategyValidation.ts",
         "2bd362848ee8575e4167067ebdc2da5e238698015f3f52623bb17dc6d036c7b1",
         "quantai-external-strategy-validation-v1", "content_sha256",
         "42859b1ece655ad1d6cd699656913b087a6939feab5a12911dcdd055ca9431c8",
         False, "generated_descriptive_return_demo"),
    Demo("forecast", "tests/fixtures/external_forecasts_synthetic.txt",
         "2f4e3253997e649729b2e9a40439a7fbce8de4eaeac094094a06026bca0940a4",
         "quantai-external-forecast-validation-v1", "content_sha256",
         "08a9da6b79dd7f9ccc1f768505c0115a2daf3fe2f1430780775e9f31e536ba6c",
         False, "generated_descriptive_forecast_demo"),
    Demo("paper", "scripts/fixtures/paper_demo.json",
         "fb7d33f640822765698316d6fa080d3ca1e7ea7cefc819e7606229a9455e8e8a",
         "quantai.paper.receipt.v1", "receipt_sha256",
         "3f9c08adaa18c0218f03ce62f0974cfb08006a66d885691b45389bbe36276bcf",
         True, "generated_offline_paper_demo"),
    Demo("valuation", "scripts/fixtures/multicurrency_demo.json",
         "5827a3d3dc4c35b97af172615a239da5fea6a299100c71287dff5c4ec1431ad3",
         "quantai.multicurrency.receipt.v1", "receipt_sha256",
         "4d8441b7605d8402c7193026c490f1578e9fec9932ae3409f829114617552e1e",
         True, "generated_fixed_basket_valuation_demo"),
    Demo("portfolio", "scripts/fixtures/private_portfolio_intake_demo.json",
         "1675960737a2cc37f5d5556fdd892c676381e7e8c9d78bffc23495c35eea00d7",
         "quantai-private-portfolio-valuation-v1", "content_sha256",
         "7d094b7576590983b9bb37201a18d7506d8ffe602476254b2ee6a641a724a942",
         True, "generated_private_intake_demo"),
    Demo("quote", "scripts/fixtures/quote_stream_demo.json",
         "df257f0e0e0da07dc01d17d36237ddfd7bd6071ec8dc5ceaf14938461b218e91",
         "quantai.quote-stream.receipt.v1", "receipt_sha256",
         "0b52ddf8d76036db3ea7d2c9cebf6a5219f4d665824a7b709b9d3c05249ca979",
         True, "generated_quote_normalization_demo"),
)


def _sha(blob: bytes) -> str:
    return hashlib.sha256(blob).hexdigest()


def _input_bytes(demo: Demo) -> tuple[Path, bytes]:
    # A reviewed static TS literal is decoded as JSON, not evaluated as code.
    # All other demo sources have exact original file SHA-256 pins.
    path = ROOT / demo.source
    raw = read_bounded(path, MAX_SOURCE_BYTES)
    if demo.name == "strategy":
        matches = DEMO_LITERAL.findall(raw.decode("utf-8"))
        if len(matches) != 1:
            raise ValueError("generated browser strategy literal not uniquely admitted")
        literal = json.loads(matches[0])
        if type(literal) is not str:
            raise ValueError("generated strategy literal type mismatch")
        raw = literal.encode("ascii")
    if not raw or _sha(raw) != demo.input_sha256:
        raise ValueError("fixed generated source pin mismatch")
    return path, raw


def _execute(demo: Demo) -> tuple[int, bytes]:
    path, raw = _input_bytes(demo)
    if demo.name == "strategy":
        result = strategy_receipt(raw, basis="gross", clock="business_daily")
    elif demo.name == "forecast":
        result = forecast_receipt(raw, horizon_minutes=60, as_of="2024-01-17T02:00:00Z", block_length=3)
    elif demo.name == "paper":
        result = paper_receipt(paper_fixture(path, demo.input_sha256))
    elif demo.name == "valuation":
        result = valuation_receipt(valuation_fixture(path, demo.input_sha256))
    elif demo.name == "portfolio":
        result = portfolio_receipt(raw)
    elif demo.name == "quote":
        result = quote_receipt(quote_fixture(path, demo.input_sha256))
    else:
        raise ValueError("unsupported generated demo")
    return len(raw), result


def _near(actual, expected: float) -> None:
    """Floating reference anchors: same arithmetic within a declared tolerance."""
    if (type(actual) not in (int, float) or not math.isfinite(actual)
            or not math.isclose(actual, expected, rel_tol=1e-10, abs_tol=1e-12)):
        raise ValueError("generated numerical oracle mismatch")


def _rational(value, numerator: int, denominator: int = 1) -> None:
    if value != {"numerator": str(numerator), "denominator": str(denominator)}:
        raise ValueError("generated exact rational oracle mismatch")


def _count(value, expected: int) -> int:
    if type(value) is not int or value != expected:
        raise ValueError("generated integer oracle mismatch")
    return value


def _anchors(demo: Demo, obj: dict) -> dict:
    """Known generated summary checks; diagnostic metrics are not copied to manifest."""
    if demo.name == "strategy":
        if obj["scope"] != "descriptive_only" or obj["provenance"]["independent_validation"] != "not_established":
            raise ValueError("strategy scope mismatch")
        n = _count(obj["coverage"]["observations"], 6)
        _count(obj["coverage"]["nominal_daily_slots"], 6)
        _count(obj["coverage"]["unobserved_nominal_slots"], 0)
        _near(obj["strategy"]["total_return"], 0.02175800705342)
        _near(obj["benchmark"]["total_return"], 0.0049343730213787995)
        _near(obj["strategy"]["max_drawdown"], 0.02)
        _near(obj["strategy"]["annual_volatility"], 0.20931889546813492)
        _near(obj["paired"]["annual_mean_difference"], 0.714)
        if obj["cost_sensitivity"]["status"] != "available":
            raise ValueError("strategy cost oracle mismatch")
        scenarios = obj["cost_sensitivity"]["scenarios"]
        if [s["cost_bps"] for s in scenarios] != [0, 5, 10, 25, 50] or any(s["status"] != "ok" for s in scenarios):
            raise ValueError("strategy cost oracle support mismatch")
        _near(scenarios[-1]["strategy"]["total_return"], 0.014645279990709173)
        return {"count_unit": "paired_return_observations", "count": n, "cost_scenarios": 5}
    if demo.name == "forecast":
        c = obj["coverage"]
        if (obj["scope"] != "descriptive_only" or obj["provenance"]["timing_and_labels"]
                != "externally_asserted_not_independently_verified"):
            raise ValueError("forecast scope mismatch")
        n = _count(c["issued_rows"], 33)
        _count(c["matured_targets"], 32)
        _count(c["label_observed_by_cutoff"], 30)
        _count(c["issue_cluster_count"], 17)
        joint = _count(c["eligible_label_support"]["joint"], 27)
        _count(obj["paired"]["count"], joint)
        u = obj["uncertainty"]
        d = _count(u["valid_draws"], 1000)
        if u["status"] != "descriptive_percentile_only":
            raise ValueError("forecast bootstrap scope mismatch")
        _near(obj["model"]["brier"], 0.3632407407407407)
        _near(obj["baseline"]["brier"], 0.2617592592592593)
        _near(obj["paired"]["brier_gap_model_minus_baseline"], 0.10148148148148145)
        _near(obj["paired"]["clipped_log_gap_model_minus_baseline"], 0.26619318732947295)
        for actual, expected in zip(u["brier_gap_interval"], [0.037692307692307664, 0.14846739130434777], strict=True):
            _near(actual, expected)
        for actual, expected in zip(u["clipped_log_gap_interval"], [0.11517007980963287, 0.3789707339775379], strict=True):
            _near(actual, expected)
        return {"count_unit": "issued_forecast_rows", "count": n, "paired_labels": joint,
                "issue_clusters": 17, "descriptive_bootstrap_draws": d}
    if demo.name == "paper":
        if obj["mode"] != "offline-paper":
            raise ValueError("paper mode mismatch")
        s = obj["summary"]
        n = _count(s["observations"], 18)
        _count(s["ending_cash_cents"], 94957)
        _count(s["ending_bid_nav_cents"], 99807)
        _count(s["cash_residual_cents"], 0)
        _count(s["max_position_residual_lots"], 0)
        return {"count_unit": "generated_paper_events", "count": n, "actual_orders": 0,
                "synthetic_orders": s["distinct_orders"]}
    if demo.name == "valuation":
        if obj["mode"] != "offline-valuation":
            raise ValueError("valuation mode mismatch")
        return {"count_unit": "generated_valuation_snapshots", "count": 2,
                "declared_currencies": _count(len(obj["closing"]["currencies"]), 4),
                "stipulated_scenarios": _count(len(obj["scenarios"]), 3)}
    if demo.name == "portfolio":
        if obj["scope"] != "private_descriptive_fixed_basket_only":
            raise ValueError("portfolio scope mismatch")
        c = obj["coverage"]
        _count(c["currency_count"], 5)
        n = _count(c["position_count"], 3)
        _count(c["fresh_mark_count"], 3)
        _count(c["active_currency_count"], 4)
        _rational(obj["complete_portfolio"]["nav_base_minor"], 20700)
        _rational(obj["complete_portfolio"]["currency_value_hhi"], 1211, 3726)
        return {"count_unit": "generated_held_positions", "count": n, "declared_currencies": 5,
                "complete_snapshot": True}
    if demo.name == "quote":
        if obj["mode"] != "generated-offline" or obj["feed_equivalence_asserted"] is not False:
            raise ValueError("quote scope mismatch")
        n = _count(obj["envelope_count"], 26)
        admitted = _count(obj["admission_counts"]["admitted"], 14)
        projected = _count(obj["paper_quote_replay_count"], 4)
        _count(obj["paper_orders"], 0)
        _count(obj["paper_fills"], 0)
        _count(len(obj["source_streams"]), 6)
        return {"count_unit": "generated_quote_envelopes", "count": n, "admitted_quotes": admitted,
                "projected_paper_quotes": projected, "actual_orders": 0, "actual_fills": 0}
    raise ValueError("unsupported demo anchor")


def _inspect(demo: Demo, raw: bytes) -> dict:
    if not 0 < len(raw) <= MAX_RECEIPT_BYTES:
        raise ValueError("generated receipt outside output byte bound")
    obj = strict_json(raw)
    if type(obj) is not dict or obj.get("schema") != demo.receipt_schema:
        raise ValueError("native receipt expected schema mismatch")
    actual = _sha(raw)
    reference_match = actual == demo.reference_sha256
    if demo.exact_reference_required and not reference_match:
        raise ValueError("exact arithmetic reference receipt digest mismatch")
    internal = obj.get(demo.digest_field)
    body = {k: v for k, v in obj.items() if k != demo.digest_field}
    if canonical(obj)+b"\n" != raw or _sha(canonical(body)) != internal:
        raise ValueError("native canonical receipt/internal digest mismatch")
    counts = _anchors(demo, obj)
    return {
        "receipt_file": demo.receipt_name,
        "receipt_schema": demo.receipt_schema,
        "receipt_sha256": actual,
        "receipt_bytes": len(raw),
        "internal_content_sha256": internal,
        "recorded_reference_sha256": demo.reference_sha256,
        "reference_bytes_match": reference_match,
        "reference_check": "exact_required" if demo.exact_reference_required else "numerical_anchor_and_disclosed_reference",
        "classification": demo.classification,
        "generated_summary_checks_passed": True,
        "counts": counts,
    }


def compose() -> tuple[dict[str, bytes], bytes]:
    """Independently repeat every native generated calculation before output."""
    files = {}
    reports = []
    for demo in DEMOS:
        size, raw = _execute(demo)
        size_again, again = _execute(demo)
        if size != size_again or raw != again:
            raise ValueError("same-runtime native generated receipt re-execution differed")
        info = _inspect(demo, raw)
        reports.append({
            "demo": demo.name,
            "fixed_source_sha256": demo.input_sha256,
            "fixed_source_bytes": size,
            "source_pin_scope": "decoded_browser_demo_literal" if demo.name == "strategy" else "exact_fixture_file",
            "same_runtime_native_replay_verified": True,
            **info,
        })
        files[demo.receipt_name] = raw
    body = {
        "schema": SCHEMA,
        "scope": "Generated-only local commercial pilot engineering walkthrough; not customer, market or legal validation.",
        "workflow_count": len(reports),
        "workflows": reports,
        "checklist": {
            "fixed_generated_fixture_pins": "passed",
            "native_schema_and_digest_checks": "passed",
            "same_runtime_native_recomputation": "passed",
            "generated_summary_checks": "passed",
            "exact_reference_arithmetic_witnesses": "passed",
            "fresh_directory_readback": "required_before_completion_manifest",
            "customer_workflow_acceptance": "not_run",
            "commercial_eligibility_review": "not_run",
        },
        "authorization": dict(AUTHORIZATION),
        "limitations": list(LIMITATIONS),
    }
    manifest = canonical({**body, "manifest_content_sha256": _sha(canonical(body))}) + b"\n"
    if len(manifest) > MAX_MANIFEST_BYTES:
        raise ValueError("generated pilot manifest exceeds byte bound")
    return files, manifest


def _output_path(path: Path) -> Path:
    path = _checked_local_path(path, exists=False)
    if not NAME.fullmatch(path.name) or DEVICE.fullmatch(path.name):
        raise ValueError("invalid local pilot directory basename")
    # Do not create a seemingly private run inside tracked code/static assets.
    # The repository's explicitly ignored artifacts/ subtree is the sole
    # source-checkout exception. An outside directory must be chosen privately.
    if path.is_relative_to(ROOT):
        rel = path.relative_to(ROOT)
        if len(rel.parts) < 2 or rel.parts[0] != "artifacts":
            raise ValueError("output within checkout must be under ignored artifacts")
    return path


def _directory(path: Path) -> os.stat_result:
    info = path.lstat()
    if not stat.S_ISDIR(info.st_mode) or stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & 0x400:
        raise ValueError("pilot directory must not be a reparse or symbolic path")
    return info


def _inventory(path: Path, files: set[str]) -> None:
    observed = set()
    with os.scandir(path) as scan:
        for item in scan:
            if len(observed) >= len(files) or item.name not in files or not item.is_file(follow_symlinks=False):
                raise ValueError("unexpected pilot directory entry")
            observed.add(item.name)
    if observed != files:
        raise ValueError("incomplete pilot directory inventory")


def _readback(path: Path, files: dict[str, bytes], manifest: bytes | None = None) -> None:
    prev = _directory(path)
    expected = set(files) if manifest is None else {*files, MANIFEST}
    _inventory(path, expected)
    for name, blob in files.items():
        if read_bounded(path / name, MAX_RECEIPT_BYTES) != blob:
            raise ValueError("pilot native receipt readback mismatch")
    if manifest is not None and read_bounded(path / MANIFEST, MAX_MANIFEST_BYTES) != manifest:
        raise ValueError("pilot completion manifest readback mismatch")
    _inventory(path, expected)
    if not os.path.samestat(prev, _directory(path)):
        raise ValueError("pilot directory identity changed")


def run_pilot(path: Path) -> dict:
    """Create fresh local output; completion manifest last. Preserve any partial path."""
    path = _output_path(path)
    if path.exists() or path.is_symlink():
        raise FileExistsError("pilot destination already exists")
    files, manifest = compose()
    path.mkdir()
    for name, blob in files.items():
        write_receipt(path / name, blob)
    _readback(path, files)
    write_receipt(path / MANIFEST, manifest)
    _readback(path, files, manifest)
    return {"verified": True, "manifest_sha256": _sha(manifest), "receipt_files": len(files),
            "output_files": len(files)+1, "actual_orders": 0, "commercial_release_cleared": False}


def verify_pilot(path: Path, expected_manifest_sha256: str) -> dict:
    """Check independently pinned completion manifest, exact inventory and native reruns."""
    path = _output_path(path)
    _directory(path)
    if type(expected_manifest_sha256) is not str or not DIGEST.fullmatch(expected_manifest_sha256):
        raise ValueError("independent manifest SHA-256 required")
    _inventory(path, {*(d.receipt_name for d in DEMOS), MANIFEST})
    observed = read_bounded(path / MANIFEST, MAX_MANIFEST_BYTES)
    if _sha(observed) != expected_manifest_sha256:
        raise ValueError("pilot manifest pin mismatch")
    files, manifest = compose()
    if observed != manifest:
        raise ValueError("pilot manifest differs from local native recomposition")
    _readback(path, files, manifest)
    return {"verified": True, "manifest_sha256": expected_manifest_sha256,
            "receipt_files": len(files), "actual_orders": 0,
            "commercial_release_cleared": False}
