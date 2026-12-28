from copy import deepcopy

import pytest

from quantai.data.sec_statement_revision_preflight import sec_statement_revision_preflight


def fixture():
    recorded = "2026-01-01T12:00:00Z"

    def doc(id, form, date, accept, kind):
        return dict(
            id=id,
            form=form,
            accession=None if form == "issuer_release" else f"0000000001-24-00000{id[-1]}",
            report_end=None if form == "issuer_release" else ("2024-02-03" if id == "D1" else date),
            filed_or_release_day=date,
            accepted_label=accept,
            recorded_at=recorded,
            surface=kind,
            source_ref="generated",
        )

    def fact(id, docid, period, weeks, metric, value, tag):
        return dict(
            id=id,
            document=docid,
            period_end=period,
            weeks=weeks,
            metric=metric,
            unit="USD_million_displayed" if metric == "net_income" else "USD_per_share_displayed",
            value=value,
            concept=tag,
        )

    def correction(id, period, weeks, metric, old, delta, new):
        return dict(
            id=id,
            document="D2",
            period_end=period,
            weeks=weeks,
            metric=metric,
            unit="USD_million_displayed" if metric == "net_income" else "USD_per_share_displayed",
            as_reported=old,
            adjustment=delta,
            as_corrected=new,
        )

    return dict(
        scope="fictional_sec_statement_revision",
        issuer_cik="0000000001",
        reviewed_at=recorded,
        documents=[
            doc("D1", "10-K", "2024-03-22", "2024-03-22 16:13:42", "rendered_xbrl"),
            doc("D2", "8-K", "2024-12-11", "2024-12-11 06:58:21", "correction_exhibit"),
            doc("D3", "10-K", "2025-03-21", "2025-03-21 16:05:35", "rendered_xbrl"),
            doc("D4", "issuer_release", "2025-03-06", None, "issuer_release"),
        ],
        facts=[
            fact("F1", "D1", "2024-02-03", 53, "net_income", "105", "us-gaap:ProfitLoss"),
            fact("F2", "D3", "2024-02-03", 53, "net_income", "45", "us-gaap:ProfitLoss"),
            fact("F3", "D4", "2024-02-03", 14, "diluted_eps", "-0.47", None),
        ],
        corrections=[
            correction("C1", "2023-04-29", 13, "net_income", "155", "-4", "151"),
            correction("C2", "2023-07-29", 13, "net_income", "-22", "3", "-19"),
            correction("C3", "2023-10-28", 13, "net_income", "43", "-2", "41"),
            correction("C4", "2024-02-03", 13, "net_income", "-71", "-57", "-128"),
            correction("FY", "2024-02-03", 53, "net_income", "105", "-60", "45"),
            correction("EPS", "2024-02-03", 13, "diluted_eps", "-0.26", "-0.20", "-0.46"),
        ],
        comparisons=[
            {"earlier": "F1", "later": "FY:corrected"},
            {"earlier": "FY:corrected", "later": "F2"},
            {"earlier": "F1", "later": "F2"},
            {"earlier": "EPS:corrected", "later": "F3"},
        ],
        bridge={"annual": "FY", "quarters": ["C1", "C2", "C3", "C4"]},
    )


def test_exact_display_arithmetic_and_period_mismatch():
    r = sec_statement_revision_preflight(fixture())
    assert r["correction_count"] == 6
    assert r["comparisons"][0]["status"] == "display_only_same_period"
    assert r["comparisons"][0]["change"] == "-60"
    assert r["comparisons"][1]["change"] == "0"
    assert r["comparisons"][2]["status"] == "same_rendered_concept_and_period"
    assert r["comparisons"][2]["change"] == "-60"
    assert r["comparisons"][3]["status"] == "withheld_period_mismatch"
    assert r["comparisons"][3]["change"] is None
    assert r["bridge"]["source_quarter_weeks"] == 52
    assert r["bridge"]["annual_weeks"] == 53
    assert r["bridge"]["displayed_adjustment_residual"] == "0"
    assert r["bridge"]["status"] == "withheld_period_coverage"
    assert r["formal_amendment_document_count"] == 0
    assert r["actual_historical_receipt_verified"] is False
    assert r["raw_tagged_fact_admitted"] is False


def test_canonical_14_week_source_only_when_explicit():
    x = fixture()
    x["corrections"][3]["weeks"] = 14
    r = sec_statement_revision_preflight(x)
    assert r["bridge"]["status"] == "exact_contiguous_displayed_spans"
    assert r["bridge"]["displayed_adjustment_residual"] == "0"


def test_different_concept_is_not_silently_mapped():
    x = fixture()
    x["facts"][1]["concept"] = "us-gaap:NetIncomeLoss"
    r = sec_statement_revision_preflight(x)
    assert r["comparisons"][2]["status"] == "withheld_concept_mismatch"


def test_future_document_withholds_comparison():
    x = fixture()
    x["documents"][2]["recorded_at"] = "2026-01-01T12:00:01Z"
    r = sec_statement_revision_preflight(x)
    assert r["comparisons"][1]["status"] == "withheld_document_not_recorded"
    assert r["comparisons"][2]["status"] == "withheld_document_not_recorded"


@pytest.mark.parametrize(
    "mutation",
    [
        "wrong_adjustment",
        "no_accession",
        "wrong_surface",
        "tag_missing",
        "tag_exhibit",
        "wrong_unit",
        "wrong_decimal",
        "duplicate_doc",
        "duplicate_fact",
        "unknown_doc",
        "wrong_date",
        "wrong_scope",
        "bad_clock",
        "bad_bridge_metric",
        "duplicate_quarter",
    ],
)
def test_invalid_inputs(mutation):
    x = fixture()
    if mutation == "wrong_adjustment":
        x["corrections"][0]["adjustment"] = "-5"
    elif mutation == "no_accession":
        x["documents"][0]["accession"] = None
    elif mutation == "wrong_surface":
        x["documents"][1]["surface"] = "rendered_xbrl"
    elif mutation == "tag_missing":
        x["facts"][0]["concept"] = None
    elif mutation == "tag_exhibit":
        x["facts"][2]["concept"] = "us-gaap:EarningsPerShareDiluted"
    elif mutation == "wrong_unit":
        x["facts"][0]["unit"] = "USD"
    elif mutation == "wrong_decimal":
        x["facts"][2]["value"] = "-0.470"
    elif mutation == "duplicate_doc":
        x["documents"].append(deepcopy(x["documents"][0]))
    elif mutation == "duplicate_fact":
        x["facts"].append(deepcopy(x["facts"][0]))
    elif mutation == "unknown_doc":
        x["facts"][0]["document"] = "absent"
    elif mutation == "wrong_date":
        x["facts"][0]["period_end"] = "2024-04-01"
    elif mutation == "wrong_scope":
        x["scope"] = "validated_market_facts"
    elif mutation == "bad_clock":
        x["documents"][0]["accepted_label"] = "2024-03-22T16:13:42Z"
    elif mutation == "bad_bridge_metric":
        x["bridge"]["quarters"][3] = "EPS"
    else:
        x["bridge"]["quarters"][3] = "C1"
    with pytest.raises(ValueError):
        sec_statement_revision_preflight(x)


def test_ambiguous_duplicate_display_fact_fails_closed():
    x = fixture()
    r = deepcopy(x["facts"][0])
    r["id"] = "F-other"
    r["value"] = "108"
    x["facts"].append(r)
    with pytest.raises(ValueError, match="duplicate period"):
        sec_statement_revision_preflight(x)


def test_zero_residual_does_not_prove_period_coverage():
    r = sec_statement_revision_preflight(fixture())
    assert r["bridge"]["displayed_as_reported_residual"] == "0"
    assert r["bridge"]["displayed_as_corrected_residual"] == "0"
    assert r["bridge"]["status"] == "withheld_period_coverage"


def test_actual_form_suffix_counts_only_explicit_documents():
    x = fixture()
    x["documents"][2]["form"] = "10-K/A"
    r = sec_statement_revision_preflight(x)
    assert r["formal_amendment_document_count"] == 1
    assert r["raw_tagged_fact_admitted"] is False


def test_same_day_issuer_release_no_native_order():
    x = fixture()
    x["documents"][3]["filed_or_release_day"] = "2024-12-11"
    r = sec_statement_revision_preflight(x)
    assert r["comparisons"][3]["status"] == "withheld_native_label_order"


def test_later_recorded_correction_bridge_withholds_numbers():
    x = fixture()
    x["documents"][1]["recorded_at"] = "2026-01-01T12:00:01Z"
    r = sec_statement_revision_preflight(x)
    assert r["bridge"]["status"] == "withheld_document_not_recorded"
    assert r["bridge"]["displayed_adjustment_residual"] is None


def test_pinned_isolated_cli(tmp_path):
    import json
    import subprocess
    import sys
    from hashlib import sha256
    from pathlib import Path

    root = Path(__file__).parents[1]
    f = root / "scripts/fixtures/sec_statement_revision_preflight.synthetic.json"
    args = [
        sys.executable,
        "-I",
        str(root / "scripts/audit_sec_statement_revision_preflight.py"),
        "--input",
        str(f),
        "--expected-input-sha256",
        sha256(f.read_bytes()).hexdigest(),
    ]
    assert json.loads(subprocess.check_output(args, cwd=tmp_path)) == sec_statement_revision_preflight(
        fixture()
    )
    args[-1] = "0" * 64
    r = subprocess.run(args, cwd=tmp_path, capture_output=True)
    assert r.returncode == 2 and not r.stdout
