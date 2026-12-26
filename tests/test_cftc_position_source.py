import csv
import hashlib
import io
import zipfile
from dataclasses import replace

import pytest

from quantai.data import cftc_position_source as m


def make_raw(spec, day=m.DATES[0], code="133741"):
    raw = ["0"]*spec.width
    raw[0:8] = ["FIXTURE FUTURES", day.strftime("%y%m%d"), day.isoformat(),
                code, "CME ", "00", "133 ", "100"]
    for _, i, s in spec.categories:
        raw[i], raw[i+1] = "10", "10"
        if s is not None:
            raw[s] = "5"
    total = 40+5*sum(s is not None for _, _, s in spec.categories)
    j = spec.total_idx
    raw[j:j+4] = [str(total), str(total), str(100-total), str(100-total)]
    raw[spec.change_idx] = "0"
    raw[-6:] = ["(FIXTURE CONTRACTS)", code, "CME ", "133 ", "X", "FutOnly"]
    return raw


@pytest.mark.parametrize("spec", m.SPECS)
def test_categories_and_identity_reconciled(spec):
    row=m.parse_row(make_raw(spec),spec)
    assert row.errors==(0,0,0,0)
    assert row.oi==100
    assert row.parts["nonreportable"][2]==0
    assert set(row.parts)=={a for a,_,_ in spec.categories}|{"nonreportable"}


@pytest.mark.parametrize("field,value", [(1,"240103"),(2,"2024-01-03"),(3,"12345"),(7,"0"),
    (7,"-1"),(8,"1.5"),(8,"101"),(-1,"Combined"),(-5,"BADBAD"),(-4,"OTHER"),(-3,"OTHER")])
def test_invalid_rows(field,value):
    spec=m.SPECS[1]
    raw=make_raw(spec)
    raw[field]=value
    with pytest.raises(ValueError):
        m.parse_row(raw,spec)


def test_nonzero_residual_quarantined_not_repaired():
    spec=m.SPECS[1]
    raw=make_raw(spec)
    raw[spec.total_idx]="59"
    row=m.parse_row(raw,spec)
    assert row.errors==(-1,0,1,0)
    with pytest.raises(ValueError):
        m.profile([row]*12)


def test_weekly_published_change_missing():
    spec=m.SPECS[1]
    raw=make_raw(spec)
    raw[spec.change_idx]="."
    assert m.parse_row(raw,spec).provider_change is None
    raw[spec.change_idx]="NaN"
    with pytest.raises(ValueError):
        m.parse_row(raw,spec)


def test_profile_exact_share_and_suppression():
    spec=m.SPECS[1]
    raw=make_raw(spec)
    row=m.parse_row(raw,spec)
    assert m.profile([row]*11)["suppressed"]
    assert m.profile([row]*12)["category_mean_matched_spreading_share_ticks"]["dealer"]==5000
    assert m.profile([row]*12)["category_mean_net_share_ticks"]["dealer"]==0


def test_change_coverage_gap_mismatch_and_unit():
    spec=replace(m.SPECS[1],selected=("133741",))
    rows=[m.parse_row(make_raw(spec,m.DATES[i]),spec) for i in (0,1,3,4,5)]
    rows[1]=replace(rows[1],provider_change=1)
    rows[3]=replace(rows[3],units="CHANGED")
    rows[4]=replace(rows[4],units="CHANGED",provider_change=None)
    report=m.summarize(rows,spec)
    c=report["coverage_and_change_counts"]
    assert c["candidate_adjacent_pairs"]==4
    assert c["published_oi_change_mismatch_pairs"]==1
    assert c["gap_pairs"]==1
    assert c["identity_or_unit_change_pairs"]==1
    assert c["provider_change_missing_pairs"]==1
    assert report["fixed_selected_codes"]["133741"]["first_half_profile"]["suppressed"]


def test_zip_exact_member_and_header_tamper():
    spec=m.SPECS[1]
    output=io.BytesIO()
    with zipfile.ZipFile(output,"w",compression=zipfile.ZIP_STORED) as z:
        z.writestr(spec.member,b"hello")
    blob=output.getvalue()
    spec=replace(spec,archive_bytes=len(blob),expanded_bytes=5,compressed_bytes=5,
                 payload_sha=hashlib.sha256(b"hello").hexdigest())
    assert m.unzip(blob,spec)==b"hello"
    with pytest.raises(ValueError):
        m.unzip(blob,replace(spec,member="different.txt"))
    with pytest.raises(ValueError):
        m.parse_payload(b"hello",spec)


def test_duplicate_row_rejects():
    spec=m.SPECS[1]
    header=[f"field{i}" for i in range(spec.width)]
    output=io.StringIO()
    w=csv.writer(output)
    w.writerow(header)
    w.writerow(make_raw(spec))
    w.writerow(make_raw(spec))
    blob=output.getvalue().encode()
    spec=replace(spec,expanded_bytes=len(blob),payload_sha=hashlib.sha256(blob).hexdigest(),
                 header_sha=hashlib.sha256("\x1f".join(header).encode()).hexdigest())
    with pytest.raises(ValueError,match="duplicate"):
        m.parse_payload(blob,spec)


def test_missing_or_bad_pin(tmp_path):
    with pytest.raises((ValueError,OSError)):
        m.receipt_bytes(tmp_path)
    p=tmp_path/"data"
    p.write_bytes(b"wrong")
    with pytest.raises(ValueError):
        m.pinned(p,"a"*64,100)
