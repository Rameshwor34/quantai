"""Offline accession-pinned filing text feature, generated evaluation only.

No network, unlicensed news scraping, authentication of legal rights,
actual sentiment forecast, actual trades, or economic utility claim.
"""

from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime, time, timedelta
from fractions import Fraction as F
from html.parser import HTMLParser
from pathlib import Path

from quantai.data.security_master import _fraction, _id, _keys, _text, _utc
from quantai.paper.journal import read_bounded
from quantai.research import sec_fundamentals_admission as sec

SCHEMA = "quantai-local-filing-text-v1"
POS = frozenset(("growth", "improvement", "recovery", "resilient", "strength"))
NEG = frozenset(("risk", "loss", "impairment", "uncertainty", "default", "decline", "adverse"))
NEGATORS = frozenset(("no", "not", "never", "without"))
SECTIONS = {"10-K": "Item 1A", "10-K/A": "Item 1A", "8-K": "Item 2.02", "8-K/A": "Item 2.02"}
FOLLOWING = {
    "Item 1A": ("Item 1B", "Item 1C", "Item 2"),
    "Item 2.02": ("Item 2.03", "Item 7.01", "Item 8.01", "Item 9.01"),
}
MAX_DOC = 2_000_000
MAX_TEXT = 500_000
MAX_FILING_AGE_DAYS = 120


def q(v):
    return None if v is None else _fraction(F(v))


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def _pin(raw, wanted, count=None):
    sec.pin(raw, wanted)
    if count is not None and (type(count) is not int or len(raw) != count):
        raise ValueError("declared exact byte count mismatch")


class VisibleText(HTMLParser):
    """Fixed textual HTML projection, not render/CSS or meaning analysis."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.skip = []
        self.parts = []
        self.length = 0

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style", "template", "noscript"):
            self.skip.append(tag)

    def handle_endtag(self, tag):
        if self.skip and tag == self.skip[-1]:
            self.skip.pop()

    def handle_data(self, data):
        if not self.skip:
            self.length += len(data)
            if self.length > MAX_TEXT:
                raise ValueError("projected filing text bound")
            self.parts.append(data)


def project(raw, primary_document):
    if type(raw) is not bytes or not 0 < len(raw) <= MAX_DOC:
        raise ValueError("bounded exact local source document required")
    text = raw.decode("utf-8-sig")
    if any(ord(c) < 32 and c not in "\r\n\t" for c in text):
        raise ValueError("unsupported source control character")
    ext = Path(primary_document).suffix.casefold()
    if ext in (".htm", ".html"):
        parser = VisibleText()
        parser.feed(text)
        parser.close()
        if parser.skip:
            raise ValueError("unclosed excluded HTML block")
        text = " ".join(parser.parts)
    elif ext != ".txt":
        raise ValueError("supported plain text or HTML primary document required")
    norm = " ".join(text.split())
    if not norm or len(norm) > MAX_TEXT:
        raise ValueError("bounded normalized source text required")
    return norm


def feature(text):
    # Fixed English lexical counts. Negation flips once if one or more
    # specified negators among prior three word tokens in same clause.
    n = positive = negative = 0
    for clause in re.split(r"[.!?;:]", text.casefold()):
        words = re.findall(r"[a-z]+(?:'[a-z]+)?", clause)
        for i, w in enumerate(words):
            n += 1
            sign = 1 if w in POS else -1 if w in NEG else 0
            if sign and any(t in NEGATORS for t in words[max(0, i - 3) : i]):
                sign *= -1
            positive += sign == 1
            negative += sign == -1
    if not n:
        raise ValueError("no supported English lexical tokens")
    return {
        "token_count": n,
        "positive_count": positive,
        "negative_count": negative,
        "net_lexical_score_per_100_words": q(F(100 * (positive - negative), n)),
    }


def _heading_at(text, offset, heading):
    if not (0 <= offset < len(text)) or (offset and text[offset - 1] != " "):
        return False
    stop = offset + len(heading)
    return text[offset:stop].casefold() == heading.casefold() and (stop == len(text) or text[stop] in " .")


def _doc_info(root, row, issuer):
    _keys(
        row,
        "accession primary_document source_url metadata_captured_utc metadata_sha256 metadata_bytes "
        "document_captured_utc document_sha256 document_bytes projection_sha256 "
        "section_id section_start section_end following_heading section_coverage",
    )
    accession = sec.accession(row["accession"])
    primary = row["primary_document"]
    if (
        type(primary) is not str
        or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,127}", primary)
        or ".." in primary
    ):
        raise ValueError("single primary document name required")
    expected = f"https://www.sec.gov/Archives/edgar/data/{int(issuer)}/{accession.replace('-', '')}/{primary}"
    if row["source_url"] != expected:
        raise ValueError("canonical declared issuer/accession primary document URI differs")
    mcap, dcap = _utc(row["metadata_captured_utc"]), _utc(row["document_captured_utc"])
    meta = read_bounded(root / f"metadata-{accession}.json", MAX_DOC)
    _pin(meta, row["metadata_sha256"], row["metadata_bytes"])
    metadata = sec.exact_json(meta)
    sub, _ = sec.submissions(
        metadata, {"cik": issuer, "sources": {"submissions": {"captured_utc": row["metadata_captured_utc"]}}}
    )
    if accession not in sub:
        raise ValueError("accession absent from supplied native metadata")
    filed, accepted, form = sub[accession]
    recent = metadata["filings"]["recent"]
    primary_list = recent.get("primaryDocument")
    if not isinstance(primary_list, list) or len(primary_list) != len(recent["accessionNumber"]):
        raise ValueError("primary document array support required")
    idx = recent["accessionNumber"].index(accession)
    if primary_list[idx] != primary or form not in SECTIONS or row["section_id"] != SECTIONS[form]:
        raise ValueError("accession/form/section/primary document mismatch")
    if accepted > dcap or filed > dcap.date():
        raise ValueError("source document capture precedes filing metadata")
    raw = read_bounded(root / f"document-{accession}.bin", MAX_DOC)
    _pin(raw, row["document_sha256"], row["document_bytes"])
    normalized = project(raw, primary)
    _pin(normalized.encode(), row["projection_sha256"])
    lo, hi = row["section_start"], row["section_end"]
    section = row["section_id"]
    following = row["following_heading"]
    if (
        type(lo) is not int
        or type(hi) is not int
        or not 0 <= lo < hi < len(normalized)
        or not _heading_at(normalized, lo, section)
        or following not in FOLLOWING[section]
        or not _heading_at(normalized, hi, following)
        or row["section_coverage"] != "complete_declared_section"
    ):
        raise ValueError("explicit projected section and following heading coverage required")
    # Exact supplied boundaries, not independently verified structural
    # completeness or CSS-visible text. Heading names are excluded from count.
    section_body = normalized[lo + len(section) : hi].strip(" .")
    stats = feature(section_body)
    proxy = max(
        accepted + timedelta(hours=24),
        datetime.combine(filed + timedelta(days=1), time.min, sec.NY).astimezone(accepted.tzinfo),
    )
    available = max(proxy, mcap, dcap)
    return {
        "accession": accession,
        "form": form,
        "section_id": section,
        "accepted_utc": accepted,
        "available_utc": available,
        "metadata_capture": mcap,
        "document_capture": dcap,
        "feature": stats,
        "document_sha256": row["document_sha256"],
        "projection_sha256": row["projection_sha256"],
    }


def _fraction_value(v):
    return F(v["numerator"], v["denominator"])


def _fit(data, features):
    """Ridge with unpenalized intercept, fixed dimensionless feature scales."""
    n = len(data)
    x = [[F(1), *(r[k] for k in features)] for r in data]
    y = [r["target_bp"] for r in data]
    p = len(x[0])
    # Fixed objective mean squared bp-error + 0.1 * sum(slopes^2).
    a = [
        [sum(row[i] * row[j] for row in x) / n + (F(1, 10) if i == j and i else 0) for j in range(p)]
        for i in range(p)
    ]
    b = [sum(row[i] * v for row, v in zip(x, y, strict=True)) / n for i in range(p)]
    m = [row[:] + [rhs] for row, rhs in zip(a, b, strict=True)]
    for i in range(p):
        piv = next((k for k in range(i, p) if m[k][i]), None)
        if piv is None:
            raise ArithmeticError("singular explicit fit")
        m[i], m[piv] = m[piv], m[i]
        v = m[i][i]
        m[i] = [z / v for z in m[i]]
        for k in range(p):
            if k == i:
                continue
            v = m[k][i]
            m[k] = [t - v * u for t, u in zip(m[k], m[i], strict=True)]
    beta = [row[-1] for row in m]
    if any(sum(t * u for t, u in zip(row, beta, strict=True)) != v for row, v in zip(a, b, strict=True)):
        raise ArithmeticError("exact ridge normal equations failed")
    return beta


def _predict(beta, features, r):
    return beta[0] + sum(v * r[k] for v, k in zip(beta[1:], features, strict=True))


def _evaluation(doc, queries):
    _keys(doc, "fit_freeze_utc report_utc fit_ids later_ids rows")
    freeze, report = _utc(doc["fit_freeze_utc"]), _utc(doc["report_utc"])
    if report <= freeze or len({v["section_id"] for v in queries.values()}) != 1:
        raise ValueError("single fixed section and later report cutoff required")
    rows = doc["rows"]
    if type(rows) is not list or len(rows) < 7 or len(rows) > 64:
        raise ValueError("bounded fixed generated evaluation roster required")
    all_ids = list(queries)
    if len(rows) != len(all_ids) or [r.get("query_id") for r in rows] != all_ids:
        raise ValueError("fixed query and evaluation roster differ")
    fit, later = [], []
    missing = []
    lag = None
    last_end = None
    for i, r in enumerate(rows):
        _keys(
            r, "query_id role baseline_bp baseline_observed_utc target_bp target_end_utc target_observed_utc"
        )
        key = r["query_id"]
        issue = queries[key]["issue"]
        end, obs, baseline_at = (
            _utc(r["target_end_utc"]),
            _utc(r["target_observed_utc"]),
            _utc(r["baseline_observed_utc"]),
        )
        if (
            baseline_at >= issue
            or not issue < end <= obs < report
            or (last_end is not None and issue <= last_end)
        ):
            raise ValueError("nonoverlapping prospective clock order required")
        last_end = end
        role = r["role"]
        if role not in ("lag_seed", "fit", "later") or (i == 0) != (role == "lag_seed"):
            raise ValueError("one initial lag seed and fixed fit/later roles required")
        if role == "later":
            if issue < freeze:
                raise ValueError("later issue before fit freeze")
        elif obs >= freeze:
            raise ValueError("fit/seed label not strictly known before freeze")
        for v in (r["baseline_bp"], r["target_bp"]):
            if type(v) is not int or abs(v) > 10000:
                raise ValueError("bounded generated integer bp inputs required")
        selected = queries[key]["selected"]
        current = (
            None
            if selected is None
            else _fraction_value(selected["feature"]["net_lexical_score_per_100_words"]) / 10
        )
        if role != "lag_seed":
            if current is None or lag is None:
                missing.append(key)
            rec = {
                "id": key,
                "baseline": F(r["baseline_bp"], 100),
                "text": current,
                "lag_text": lag,
                "target_bp": F(r["target_bp"]),
            }
            (fit if role == "fit" else later).append(rec)
        lag = current
    if (
        doc["fit_ids"] != [r["id"] for r in fit]
        or doc["later_ids"] != [r["id"] for r in later]
        or len(fit) < 4
        or len(later) < 2
        or any(all_ids.index(a["id"]) > all_ids.index(b["id"]) for a in fit for b in later)
    ):
        raise ValueError("exact prespecified fit/later roster required")
    if missing:
        return {
            "status": "withheld_incomplete_fixed_text_or_lag_support",
            "unsupported_query_ids": missing,
            "fit_ids": doc["fit_ids"],
            "later_ids": doc["later_ids"],
        }
    models = {
        "prior_mean": (),
        "numeric_only": ("baseline",),
        "numeric_plus_text": ("baseline", "text"),
        "numeric_plus_prior_issue_text_placebo": ("baseline", "lag_text"),
    }
    out = {}
    for name, cols in models.items():
        beta = _fit(fit, cols)
        pred = [_predict(beta, cols, r) for r in later]
        error = [v - r["target_bp"] for v, r in zip(pred, later, strict=True)]
        out[name] = {
            "features": list(cols),
            "fixed_prior_coefficients_bp": [q(v) for v in beta],
            "later_mse_bp2": q(sum(x * x for x in error) / len(error)),
            "later_mae_bp": q(sum(abs(x) for x in error) / len(error)),
            "later_rows": [
                {"query_id": r["id"], "target_bp": q(r["target_bp"]), "prediction_bp": q(v)}
                for r, v in zip(later, pred, strict=True)
            ],
        }
    return {
        "status": "generated_fixed_prior_forecast_error_comparison",
        "fit_ids": doc["fit_ids"],
        "later_ids": doc["later_ids"],
        "ridge_penalty": q(F(1, 10)),
        "model_results": out,
        "economic_utility_status": "not_evaluated_no_real_market_costs_or_execution",
        "scope": "No actual model efficacy, trading return or economic utility claim; lag is prior issue's admitted feature, not future placebo.",
    }


def audit(root: Path, expected_manifest_sha256: str):
    raw = read_bounded(root / "manifest.json", MAX_DOC)
    _pin(raw, expected_manifest_sha256)
    d = sec.exact_json(raw)
    _keys(d, "schema classification cik rights_scope approval_ref filings queries generated_evaluation")
    if d["schema"] != SCHEMA or d["classification"] not in (
        "generated_fixture",
        "caller_authorized_private_unverified_text",
    ):
        raise ValueError("explicit generated or separately authorized local private text required")
    generated = d["classification"] == "generated_fixture"
    issuer = sec.cik(d["cik"])
    if issuer != d["cik"]:
        raise ValueError("canonical declared issuer CIK required")
    if generated:
        if d["rights_scope"] != "generated_fixture" or d["approval_ref"] is not None:
            raise ValueError("generated-only scope")
    else:
        if (
            d["rights_scope"] != "caller_declared_private_research_only"
            or d["generated_evaluation"] is not None
        ):
            raise ValueError(
                "private approved real input admits features only, not generated-market evaluation"
            )
        _text(d["approval_ref"], "caller-declared approved use reference", 256)
    if type(d["filings"]) is not list or not 1 <= len(d["filings"]) <= 32:
        raise ValueError("bounded explicit filings roster")
    info = {}
    for row in d["filings"]:
        r = _doc_info(root, row, issuer)
        if r["accession"] in info:
            raise ValueError("duplicate accession")
        info[r["accession"]] = r
    if type(d["queries"]) is not list or not 1 <= len(d["queries"]) <= 64:
        raise ValueError("bounded query roster")
    queries = {}
    prev = None
    for query in d["queries"]:
        _keys(query, "query_id issue_utc section_id")
        key = _id(query["query_id"], "query ID")
        issue = _utc(query["issue_utc"])
        secid = query["section_id"]
        if key in queries or (prev is not None and issue <= prev) or secid not in FOLLOWING:
            raise ValueError("unique ordered query and explicit section required")
        prev = issue
        eligible = [
            r
            for r in info.values()
            if r["section_id"] == secid
            and r["available_utc"] < issue
            and issue - r["accepted_utc"] <= timedelta(days=MAX_FILING_AGE_DAYS)
        ]
        latest = max((r["accepted_utc"] for r in eligible), default=None)
        tied = [r for r in eligible if r["accepted_utc"] == latest]
        selected = tied[0] if len(tied) == 1 else None
        queries[key] = {
            "issue": issue,
            "section_id": secid,
            "selected": selected,
            "status": "conditional_caller_declared_source_support"
            if selected
            else "withheld_conflict_or_unavailable",
        }
    # No text, source bytes or original source values appear in output.
    result = {
        "schema": "quantai-local-filing-text-report-v1",
        "manifest_sha256": digest(raw),
        "classification": d["classification"],
        "maximum_filing_age_days": MAX_FILING_AGE_DAYS,
        "scope": "Private source admission and fixed lexical diagnostic only; rights/section extraction completeness/issuer provenance are caller-declared, not independently certified; no network or actual forecast.",
        "lexicon": {
            "positive": sorted(POS),
            "negative": sorted(NEG),
            "negators": sorted(NEGATORS),
            "negation_window_prior_words": 3,
        },
        "queries": [
            {
                "query_id": k,
                "issue_utc": v["issue"].isoformat(),
                "status": v["status"],
                "selected_accession": None if v["selected"] is None else v["selected"]["accession"],
                "selected_available_utc": None
                if v["selected"] is None
                else v["selected"]["available_utc"].isoformat(),
                "selected_acceptance_utc": None
                if v["selected"] is None
                else v["selected"]["accepted_utc"].isoformat(),
                "selected_document_sha256": None
                if v["selected"] is None
                else v["selected"]["document_sha256"],
                "feature": None if v["selected"] is None else v["selected"]["feature"],
            }
            for k, v in queries.items()
        ],
        "generated_evaluation": _evaluation(d["generated_evaluation"], queries)
        if generated and d["generated_evaluation"] is not None
        else None,
    }
    result["receipt_sha256"] = hashlib.sha256(
        json.dumps(result, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()
    return result
