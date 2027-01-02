"""Guard the narrow allowance for four independently verified public digests."""
from __future__ import annotations

import ast
import hashlib
import re
import tomllib
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SOURCES = (
    ("audit_treasury_coupon_auctions.py", "financial_treasury_coupon_auction_review.md"),
    ("audit_treasury_delayed_issue.py", "financial_treasury_delayed_issue_review.md"),
    ("audit_treasury_tips_auctions.py", "financial_treasury_tips_auction_review.md"),
    ("audit_treasury_auction_curve_context.py", "financial_treasury_auction_curve_context.md"),
)


def declared_digest(filename):
    module = ast.parse((ROOT / "scripts" / filename).read_text())
    declarations = [n for n in module.body
                    if isinstance(n, ast.Assign) and any(
                        isinstance(t, ast.Name) and t.id == "API_SHA" for t in n.targets)]
    assert len(declarations) == 1
    value = ast.literal_eval(declarations[0].value)
    assert type(value) is str and re.fullmatch("[0-9a-f]{64}", value)
    return value


def allowances():
    config = tomllib.loads((ROOT / ".gitleaks.toml").read_text())
    assert config["extend"]["useDefault"] is True
    assert len(config["rules"]) == 1
    assert config["rules"][0]["id"] == "generic-api-key"
    return [a for a in config["rules"][0]["allowlists"]
            if a["description"].startswith(("B58 ", "B59 ", "B60 ", "B61 "))]


def accepts(allowance, path, value):
    assert allowance["condition"] == "AND"
    assert allowance["regexTarget"] == "secret"
    return (any(re.search(pattern, path) for pattern in allowance["paths"])
            and any(re.search(pattern, value) for pattern in allowance["regexes"]))


def test_one_narrow_allowance_per_public_response():
    assert len(allowances()) == len(SOURCES) == 4
    for filename, report in SOURCES:
        digest = declared_digest(filename)
        doc = (ROOT / "reports" / report).read_text()
        assert digest in doc
        assert "https://api.fiscaldata.treasury.gov/services/api/fiscal_service/" in doc
        path = "scripts/" + filename
        matches = [a for a in allowances() if accepts(a, path, digest)]
        assert len(matches) == 1
        assert matches[0]["paths"] == [r"^(?:.*/)?" + re.escape(path).replace(r"\/", "/") + "$"]
        assert matches[0]["regexes"] == ["^" + digest + "$"]


@pytest.mark.parametrize("source", SOURCES)
def test_wrong_path_other_digest_and_fictional_token_do_not_match(source):
    filename = source[0]
    path = "scripts/" + filename
    own = declared_digest(filename)
    unrelated = "scripts/unrelated.py"
    generated = hashlib.sha256(b"fictional digest regression test, no credential").hexdigest()
    other = [declared_digest(f) for f, _ in SOURCES if f != filename]
    for allowance in allowances():
        assert not accepts(allowance, unrelated, own)
        assert not accepts(allowance, path, generated)
        assert all(not accepts(allowance, path, wrong) for wrong in other)
        assert not accepts(allowance, path + ".bak", own)
