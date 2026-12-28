"""Bounded retrospective Census BFS category bridge; never a security mapping."""

import csv
import hashlib
import io
import re
from collections import Counter, defaultdict
from decimal import Decimal


def _strict_rows(raw):
    try:
        yield from csv.reader(io.StringIO(raw.decode("ascii"), newline=""), strict=True)
    except (csv.Error, UnicodeError) as exc:
        raise ValueError("invalid native CSV encoding or syntax") from exc


def bfs_bridge_diagnostics(raw: bytes, expected_sha256: str):
    """Check a privately supplied pinned BFS 2022→2017 percentage-weight table.

    The Census table is an aggregate retrospective business-application bridge,
    not a general NAICS concordance, security mapping or invertible matrix.
    Caller pin consistency does not establish historical receipt/source truth.
    """
    if type(raw) is not bytes or not 0 < len(raw) <= 1_000_000:
        raise ValueError("bounded native bytes required")
    if hashlib.sha256(raw).hexdigest() != expected_sha256:
        raise ValueError("native source digest differs")
    rows = _strict_rows(raw)
    if next(rows, None) != ["tab_22", "tab_17", "weight"]:
        raise ValueError("unexpected native header")
    new, old = defaultdict(list), defaultdict(list)
    seen = set()
    for row in rows:
        if len(row) != 3 or len(seen) >= 10000:
            raise ValueError("invalid native row shape or count")
        n, o, w = row
        if not all(re.fullmatch(r"(?:[0-9]{3}|[0-9]{2}(?:/[0-9]{2})?-NFD)", k) for k in (n, o)):
            raise ValueError("invalid category label")
        if (n, o) in seen or not re.fullmatch(r"[0-9]{1,3}\.[0-9]{1,4}", w):
            raise ValueError("duplicate edge or invalid displayed weight")
        v = Decimal(w)
        if not 0 < v <= 100:
            raise ValueError("invalid positive percentage")
        seen.add((n, o))
        new[n].append(v)
        old[o].append(v)
    if not seen:
        raise ValueError("empty native table")
    sums = [sum(vals) for vals in new.values()]
    reverse = [sum(vals) for vals in old.values()]
    # Native values have at most four decimal places (zero padding is optional).
    # Each four-decimal printed value can differ by half its last decimal unit.
    residuals = [abs(sum(v) - 100) for v in new.values()]
    for vals, residual in zip(new.values(), residuals, strict=True):
        if residual > Decimal("0.00005") * len(vals):
            raise ValueError("new-group sum outside four-decimal rounding support")

    def display(value):
        return f"{value:.4f}"

    return {
        "scope": "retrospective_bfs_business_application_weights",
        "native_sha256": expected_sha256,
        "edges": len(seen),
        "new_groups": len(new),
        "old_groups": len(old),
        "new_group_degree_counts": dict(sorted(Counter(map(len, new.values())).items())),
        "old_group_degree_counts": dict(sorted(Counter(map(len, old.values())).items())),
        "new_group_sum_min_pct": display(min(sums)),
        "new_group_sum_max_pct": display(max(sums)),
        "maximum_abs_new_group_residual_pct": display(max(residuals)),
        "reverse_sum_min_pct": display(min(reverse)),
        "reverse_sum_max_pct": display(max(reverse)),
        "reversal_authorized": False,
        "security_weight_use_authorized": False,
        "historical_receipt_verified": False,
    }


def classification_version_comparison(spec):
    """Fresh matched same-mark exposure comparison, not security identity inference.

    Both taxonomy version and individual mapping must be effective and strictly
    prior available. Unknown never falls back to an earlier version. Equal code
    strings across different vintages do not establish equal economic meaning.
    Divide every result by the full stipulated common opening value.
    """
    from fractions import Fraction

    def fields(r, expected):
        if not isinstance(r, dict) or set(r) != set(expected.split()):
            raise ValueError("invalid record shape")

    def text(s):
        if not isinstance(s, str) or not 1 <= len(s) <= 100:
            raise ValueError("invalid identity")
        return s

    def integer(x):
        if type(x) is not int or not 0 <= x <= 10**12:
            raise ValueError("invalid nonnegative integer")
        return x

    def bounded(seq):
        if not isinstance(seq, list) or not 1 <= len(seq) <= 10000:
            raise ValueError("invalid record count")
        return seq

    fields(spec, "scope versions before_issue after_issue holdings classifications")
    if spec["scope"] != "fictional_versioned_classification":
        raise ValueError("fictional scope only")
    before, after = integer(spec["before_issue"]), integer(spec["after_issue"])
    if before >= after:
        raise ValueError("comparison issues must advance")
    versions = {}
    effective_seen = set()
    for row in bounded(spec["versions"]):
        fields(row, "version effective available")
        version, effective, available = (
            text(row["version"]),
            integer(row["effective"]),
            integer(row["available"]),
        )
        if version in versions or effective in effective_seen:
            raise ValueError("ambiguous version identity/effective clock")
        effective_seen.add(effective)
        versions[version] = (effective, available)

    def active(issue):
        supported = [v for v, (e, a) in versions.items() if e <= issue and a < issue]
        return max(supported, key=versions.get) if supported else None

    values = {}
    for h in bounded(spec["holdings"]):
        fields(h, "asset opening_value_minor")
        asset = text(h["asset"])
        if asset in values:
            raise ValueError("duplicate holding")
        values[asset] = integer(h["opening_value_minor"])
    total = sum(values.values())
    if not total:
        raise ValueError("nonpositive opening value")
    records = defaultdict(dict)
    for row in bounded(spec["classifications"]):
        fields(row, "asset version effective available country sector")
        asset, version = text(row["asset"]), text(row["version"])
        effective, available = integer(row["effective"]), integer(row["available"])
        if asset not in values or version not in versions or effective < versions[version][0]:
            raise ValueError("unknown asset/version or premature effective mapping")
        pair = (effective, available)
        group = records[asset, version]
        if pair in group:
            raise ValueError("ambiguous mapping revision")
        group[pair] = tuple(None if row[k] is None else text(row[k]) for k in ("country", "sector"))

    def mapping(asset, version, issue):
        group = records.get((asset, version), {})
        support = [k for k in group if k[0] <= issue and k[1] < issue]
        return group[max(support)] if support else (None, None)

    bv, av = active(before), active(after)
    state = {"before_version": bv, "after_version": av}
    by_axis = {
        a: {"same": 0, "changed": 0, "unknown": 0, "before": Counter(), "after": Counter()}
        for a in ("country", "sector")
    }
    for asset, value in values.items():
        old, new = mapping(asset, bv, before), mapping(asset, av, after)
        for axis, a, b in zip(("country", "sector"), old, new, strict=True):
            m = by_axis[axis]
            key = "unknown" if a is None or b is None else "same" if a == b else "changed"
            m[key] += value
            if a is not None:
                m["before"][a] += value
            if b is not None:
                m["after"][b] += value
    for axis, m in by_axis.items():
        assert m["same"] + m["changed"] + m["unknown"] == total
        for k, label in (("same", "code_same"), ("changed", "code_changed"), ("unknown", "unknown")):
            state[f"{axis}_{label}_weight"] = str(Fraction(m[k], total))
        for period in ("before", "after"):
            weights = m[period]
            state[f"{period}_{axis}_weights"] = {
                k: str(Fraction(v, total)) for k, v in sorted(weights.items())
            }
            state[f"{period}_{axis}_unknown_weight"] = str(Fraction(total - sum(weights.values()), total))
    return {
        "scope": spec["scope"],
        "opening_value_minor": total,
        **state,
        "attributed_actual_issuer_migration": False,
        "cross_version_equal_code_equivalence_proven": False,
        "actual_security_mapping_validated": False,
    }
