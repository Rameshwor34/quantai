"""Separate source-routing guard: no access or public/paid/export clearance by inference."""
from pathlib import Path

import pytest

from quantai.research.commercial_sources import POLICY_SHA256
from quantai.research.documentary_source_routing import (
    MANIFEST_SHA,
    assess_documentary_route,
    load_documentary_manifest,
)

ROOT=Path(__file__).resolve().parents[1]
MANIFEST=ROOT/"reports/documentary_source_routing.json"


def test_actual_manifest_and_unchanged_pinned_product_policy():
    import hashlib
    rows=load_documentary_manifest(MANIFEST)
    assert len(rows)==13
    assert rows["sec-fundamentals-api"]["class"]=="access-blocked"
    assert rows["uscf-sponsor-display"]["class"]=="private-sponsor-display"
    assert rows["bny-adr-notice"]["class"]=="identifier-notice"
    assert rows["jpx-calendar"]["class"]=="calendar-documentary"
    assert hashlib.sha256((ROOT/"reports/commercial_source_policy.json").read_bytes()).hexdigest()==POLICY_SHA256
    assert all((ROOT/"reports"/p).exists() for r in rows.values() for p in r["reports"])


@pytest.mark.parametrize("purpose",["commercial_internal","paid_customer_report","raw_redistribution",
                                    "derived_data_export","model_training","identifier_database","source_acquisition"])
@pytest.mark.parametrize("source",["treasury-fiscal-data","uscf-sponsor-display","nyfed-sofr","bny-adr-notice",
                                   "fed-board-h10","jpx-calendar","macys-issuer"])
def test_no_commercial_or_redistribution_by_documentary_source(source,purpose):
    r=assess_documentary_route(MANIFEST,(source,),purpose)
    assert r["status"]=="blocked"
    assert not r["permission_verified"] and not r["commercial_clearance"]
    assert not r["raw_redistribution_cleared"] and not r["derived_export_cleared"]


def test_limited_documentary_summary_never_permission():
    r=assess_documentary_route(MANIFEST,("uscf-sponsor-display","cftc-government-orders"),
                               "public_limited_documentary_summary")
    assert r["status"]=="manual_review_required"
    assert r["source_decisions"]["uscf-sponsor-display"]=="specific_sponsor_summary_permission_review_required_no_raw_display"
    assert not r["permission_verified"]
    assert r["manifest_sha256"]==MANIFEST_SHA


def test_private_documentary_review_not_an_access_grant():
    r=assess_documentary_route(MANIFEST,("nyfed-sofr","treasury-fiscal-data"),"private_documentary_review")
    assert r["status"]=="manual_review_required" and not r["permission_verified"]


@pytest.mark.parametrize("purpose",["private_documentary_review","public_limited_documentary_summary","source_acquisition"])
def test_blocked_or_unknown_source_dominates(purpose):
    a=assess_documentary_route(MANIFEST,("fed-board-h10","sec-fundamentals-api"),purpose)
    b=assess_documentary_route(MANIFEST,("toyota-issuer","unknown-new-feed"),purpose)
    assert a["status"]==b["status"]=="blocked"
    assert a["source_decisions"]["sec-fundamentals-api"]=="source_access_blocked_no_retry"
    assert b["source_decisions"]["unknown-new-feed"]=="unknown_source_blocked"


@pytest.mark.parametrize(("sources","purpose"),[
    ((),"private_documentary_review"),(("fed-board-h10","fed-board-h10"),"private_documentary_review"),
    (["fed-board-h10"],"private_documentary_review"),(("fed-board-h10",),"approved"),
    ((True,),"private_documentary_review"),
])
def test_bad_lineage_or_purpose_refused(sources,purpose):
    with pytest.raises(ValueError):
        assess_documentary_route(MANIFEST,sources,purpose)


def test_changed_manifest_without_separate_pinned_review_refused(tmp_path):
    p=tmp_path/"changed.json"
    p.write_bytes(MANIFEST.read_bytes()+b" ")
    with pytest.raises(ValueError,match="manifest pin"):
        load_documentary_manifest(p)
