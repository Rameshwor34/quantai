import base64
import json

import pytest

from quantai.paper.model import canonical
from quantai.research import dependency_advisory_review as a

START = "2026-12-01T00:00:00Z"
END = "2026-12-01T00:01:00Z"


def plan(n=3):
    return {"schema": a.PLAN, "revision": "a"*40, "inventory_sha256": "b"*64,
            "queries": [{"ecosystem": "PyPI", "name": f"test{i:03d}", "version": "1.0.0",
                         "declared_positions": 1} for i in range(n)]}


def capture(p, results, mode="generated_fixture", status="http_200"):
    raw = canonical({"results":results}) if status == "http_200" else None
    return {"schema": a.CAPTURE, "mode": mode, "plan_sha256": a.paths._sha(canonical(p)+b"\n"),
            "started_utc": START, "completed_utc": END, "batches": [
                {"offset": 0, "count": len(p["queries"]), "status": status,
                 "raw_response_base64": base64.b64encode(raw).decode() if raw else None,
                 "response_sha256": a.paths._sha(raw) if raw else None}]}


def v(name="GHSA-test-0001"):
    return {"id": name, "modified": "2026-11-30T00:00:00.123456789Z"}


def test_generated_hand_oracle_no_current_coverage():
    p = plan()
    c = capture(p, [{"vulns":[v()]}, {}, {"next_page_token":"more"}])
    b = a.summarize(p,c,END)
    assert b["captured_result_counts"] == {"matches_returned":1, "no_matches_returned":1,
                                            "pagination_incomplete":1}
    assert b["captured_advisory_matches_nonunique"] == 1
    assert b["captured_complete_queries"] == 2 and b["current_source_reviewed_query_count"] == 0
    assert not any(b["authorization"].values())


def test_no_match_not_security_certification():
    p = plan()
    b = a.summarize(p,capture(p,[{}, {}, {}],"live_public_query_observation"),END)
    assert b["current_source_reviewed_query_count"] == 3
    assert b["review_state"] == "all_queries_complete_at_capture_not_security_clearance"
    assert b["authorization"]["zero_vulnerability_claim"] is False


def test_stale_not_current():
    p = plan()
    b = a.summarize(p,capture(p,[{}, {"vulns":[v()]}, {}],"live_public_query_observation"),
                    "2026-12-09T00:00:00Z")
    assert b["freshness"] == "stale" and b["current_source_reviewed_query_count"] == 0
    assert b["captured_advisory_matches_nonunique"] == 1


@pytest.mark.parametrize("status", ["http_error", "network_or_transport_unavailable", "response_size_unverified"])
def test_failure_unknown(status):
    p=plan()
    b=a.summarize(p,capture(p,[],status=status),END)
    assert b["captured_unknown_queries"] == 3 and b["captured_complete_queries"] == 0


@pytest.mark.parametrize("result", [[], {"unknown":True}, {"vulns":None}, {"vulns":[v(),v()]},
                                    {"vulns":[{"id":"evil<script>","modified":START}]},
                                    {"vulns":[{"id":"X-1","modified":"bad"}]}, {"next_page_token":None}])
def test_malformed_row_unknown(result):
    p=plan(1)
    b=a.summarize(p,capture(p,[result]),END)
    assert b["captured_result_counts"] == {"response_shape_unverified":1}


def test_wrong_result_cardinality_unknown():
    p=plan()
    b=a.summarize(p,capture(p,[{}]),END)
    assert b["captured_unknown_queries"] == 3


def test_future_record_unknown():
    p=plan(1)
    b=a.summarize(p,capture(p,[{"vulns":[{"id":"X-1","modified":"2026-12-03T00:00:00Z"}]}]),END)
    assert b["captured_result_counts"] == {"response_time_unverified":1}


@pytest.mark.parametrize("field,value", [("plan_sha256","0"*64), ("started_utc","2026-12-02T00:00:00Z"),
                                        ("completed_utc","2026-12-03T00:00:00Z"), ("mode","certified")])
def test_invalid_capture_header(field,value):
    p=plan()
    c=capture(p,[{}, {}, {}])
    c[field]=value
    with pytest.raises(ValueError):
        a.summarize(p,c,END)


@pytest.mark.parametrize("field,value",[("offset",1),("count",False),("response_sha256","0"*64),
                                       ("raw_response_base64","!invalid!")])
def test_response_commitment_or_order(field,value):
    p=plan()
    c=capture(p,[{}, {}, {}])
    c["batches"][0][field]=value
    with pytest.raises(ValueError):
        a.summarize(p,c,END)


def test_batch_coverage_not_silently_truncated():
    p=plan()
    c=capture(p,[{}, {}, {}])
    c["batches"].clear()
    with pytest.raises(ValueError):
        a.summarize(p,c,END)


def test_capture_transmits_only_public_exact_package_fields():
    p=plan(41)
    sent=[]
    def query(q):
        sent.extend(q)
        return "http_200",canonical({"results":[{} for _ in q]})
    times=iter([START,END])
    c=a.capture(p,query=query,now=lambda:next(times))
    assert len(c["batches"])==2 and len(sent)==41
    assert set(sent[0])=={"package","version"} and set(sent[0]["package"])=={"ecosystem","name"}
    assert "revision" not in str(sent)
    assert a.summarize(p,c,END)["captured_complete_queries"]==41


def test_positions_not_unique_advisory_count():
    p=plan()
    p["queries"][0]["declared_positions"]=2
    b=a.summarize(p,capture(p,[{"vulns":[v()]},{"vulns":[v()]},{}]),END)
    assert b["declared_component_position_count"]==4
    assert b["captured_advisory_matches_nonunique"]==2


def test_exact_report_replay_and_tamper(tmp_path):
    p=plan()
    c=capture(p,[{}, {"vulns":[v()]}, {}])
    path=tmp_path/"capture.json"
    path.write_bytes(canonical(c)+b"\n")
    pin=a.paths._sha(path.read_bytes())
    first=a.create(tmp_path/"a",p,path,pin,END)
    assert first==a.create(tmp_path/"b",p,path,pin,END)
    assert a.verify(tmp_path/"a",first["report_sha256"],p,path,pin,END)==first
    body=json.loads((tmp_path/"a"/a.JSON).read_bytes())
    assert body["capture_sha256"]==pin
    assert body["inventory_sha256"]==p["inventory_sha256"]
    with pytest.raises(ValueError):
        a.create(tmp_path/"a",p,path,pin,END)
    (tmp_path/"a"/a.HTML).write_bytes(b"tampered")
    with pytest.raises(ValueError):
        a.verify(tmp_path/"a",first["report_sha256"],p,path,pin,END)
    with pytest.raises(ValueError):
        a.verify(tmp_path/"b",first["report_sha256"],p,path,"0"*64,END)


def detail_for(c, record, *, status="http_200"):
    raw=canonical(record) if status=="http_200" else None
    return canonical({"schema":a.DETAIL_CAPTURE,"query_capture_sha256":a.paths._sha(canonical(c)+b"\n"),
                      "started_utc":END,"completed_utc":END,"details":[
                        {"id":"GHSA-test-0001","status":status,
                         "raw_response_base64":base64.b64encode(raw).decode() if raw else None,
                         "response_sha256":a.paths._sha(raw) if raw else None}]})+b"\n"


def record():
    return {**v(),"affected":[{"package":{"ecosystem":"PyPI","name":"test000"},
             "ranges":[{"type":"ECOSYSTEM","events":[{"introduced":"0"},{"fixed":"1.2.0"}]}]}],
             "references":[{"url":"https://github.com/vendor/project/security/advisories/GHSA-test-0001"},
                           {"url":"https://unverified.example/path"}]}


def test_detail_fixed_event_not_upgrade_and_private():
    p=plan(1)
    c=capture(p,[{"vulns":[v()]}])
    files=a._report_files(p,c,END,detail_for(c,record()),{("PyPI","test000","1.0.0"):{"direct"}})
    public=json.loads(files[a.JSON])
    private=json.loads(files[a.PRIVATE])
    assert "package_results" not in public and b"test000" not in files[a.HTML]
    assert public["advisory_details"]["detail_state_counts"]=={"matching_detail_fixed_events":1}
    row=private["package_results"][0]["advisories"][0]
    assert row["reported_fixed_range_events_not_upgrade_recommendation"]==["1.2.0"]
    assert row["vendor_advisory_urls_reported_by_osv"]==["https://github.com/vendor/project/security/advisories/GHSA-test-0001"]
    assert private["package_results"][0]["declared_roles"]==["direct"]
    assert not any(public["authorization"].values())


@pytest.mark.parametrize("kind,expected",[("different_package","affected_package_unverified"),
                                           ("withdrawn","withdrawn_record_review"),
                                           ("modified","detail_modified_differs_from_query"),
                                           ("no_fixed","matching_detail_no_fixed_event")])
def test_detail_keeps_unknown_and_no_fixed(kind,expected):
    p=plan(1)
    c=capture(p,[{"vulns":[v()]}])
    r=record()
    if kind=="different_package":
        r["affected"][0]["package"]["name"]="other"
    elif kind=="withdrawn":
        r["withdrawn"]=START
    elif kind=="modified":
        r["modified"]=START
    else:
        r["affected"][0]["ranges"]=[]
    b=a.summarize(p,c,END)
    got=a.add_details(b,c,detail_for(c,r),END)
    assert got["detail_state_counts"]=={expected:1}
    assert b["package_results"][0]["advisories"][0]["reported_fixed_range_events_not_upgrade_recommendation"]==[]


def test_detail_fail_unknown():
    p=plan(1)
    c=capture(p,[{"vulns":[v()]}])
    b=a.summarize(p,c,END)
    assert a.add_details(b,c,detail_for(c,{},status="http_error"),END)["detail_state_counts"]=={"http_error":1}


def test_generated_capture_never_network_detail():
    p=plan(1)
    c=capture(p,[{"vulns":[v()]}])
    with pytest.raises(ValueError):
        a.detail_capture(p,c,query=lambda _:pytest.fail("must not query generated fixture"))


def test_detail_pin_change_rejected():
    p=plan(1)
    c=capture(p,[{"vulns":[v()]}])
    d=json.loads(detail_for(c,record()))
    d["details"][0]["response_sha256"]="0"*64
    with pytest.raises(ValueError):
        a.add_details(a.summarize(p,c,END),c,canonical(d)+b"\n",END)
