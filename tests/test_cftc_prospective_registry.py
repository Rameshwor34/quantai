import csv
import io
import json
import zipfile
from datetime import UTC, date, datetime, timedelta

import pytest

from quantai.research import cftc_prospective_registry as r
from quantai.research.external_strategy_validation import write_receipt

TARGET=date(2030,2,5)
ISSUE=datetime(2030,2,5,tzinfo=UTC)
RELEASE=datetime(2030,2,8,20,30,tzinfo=UTC)
CREATED=datetime(2030,2,1,tzinfo=UTC)
EARLY=TARGET-timedelta(days=21)
LATEST=TARGET-timedelta(days=14)
BASE=TARGET-timedelta(days=7)
MODE=r.FIXTURE
CODE="099741"


def row(day,oi,code=CODE,units="fixture units",scope="FutOnly",errors=False):
    cells=["0"]*87
    cells[0]="GENERATED FIXTURE"
    cells[1]=day.strftime("%y%m%d")
    cells[2]=day.isoformat()
    cells[3]=code
    cells[4]="FIX"
    cells[5]="00"
    cells[6]="FIX"
    cells[7]=str(oi)
    cells[22]=cells[23]=str(oi if not errors else oi-1)
    cells[24]="0"
    cells[-6]=units
    cells[-5]=code
    cells[-4]="FIX"
    cells[-3]="FIX"
    cells[-1]=scope
    return cells


def archive(rows,header=r.HEADER,name="FinFutYY.txt"):
    stream=io.StringIO(newline="")
    w=csv.writer(stream,lineterminator="\n")
    w.writerow(header)
    w.writerows(rows)
    b=io.BytesIO()
    with zipfile.ZipFile(b,"w") as z:
        m=zipfile.ZipInfo(name,date_time=(1980,1,1,0,0,0))
        m.compress_type=zipfile.ZIP_DEFLATED
        z.writestr(m,stream.getvalue().encode())
    return b.getvalue()


def receipt(blob,captured,mode=MODE):
    return r.canonical({"mode":mode,"source":r.source_url(2030,mode),"report_year":2030,
                        "bytes":len(blob),"sha256":r.hash_bytes(blob),"captured_utc":captured.isoformat(),
                        "status":"generated" if mode==MODE else 200})+b"\n"


def spec(**kwargs):
    v={"mode":MODE,"contract_code":CODE,"target_label":TARGET.isoformat(),"issue_utc":ISSUE.isoformat(),
       "scheduled_release_utc":RELEASE.isoformat(),"schedule_source":"fixture://generated-weekly-schedule",
       "schedule_checked_utc":datetime(2030,1,31,tzinfo=UTC).isoformat()}
    v.update(kwargs)
    return r.canonical(v)+b"\n"


def prior():
    blob=archive([row(EARLY,1000),row(LATEST,1100)])
    return blob,receipt(blob,datetime(2030,1,31,tzinfo=UTC))


def outcome():
    blob=archive([row(EARLY,1001),row(LATEST,1100),row(BASE,1200),row(TARGET,1260)])
    return blob,receipt(blob,RELEASE+timedelta(hours=1))


def freeze_with(s=None,blob=None,rec=None,now=CREATED):
    if s is None:
        s=spec()
    if blob is None:
        blob,rec=prior()
    return r.freeze(s,r.hash_bytes(s),blob,rec,r.hash_bytes(rec),now)


def evaluated(packet=None,blob=None,rec=None,now=RELEASE+timedelta(hours=2)):
    p=freeze_with() if packet is None else packet
    s=spec()
    prior_blob,prior_rec=prior()
    if blob is None:
        blob,rec=outcome()
    return r.evaluate(p,r.hash_bytes(p),s,r.hash_bytes(s),prior_blob,prior_rec,r.hash_bytes(prior_rec),
                      blob,rec,r.hash_bytes(rec),now)


def test_fixture_packet_and_exact_predictions():
    p=json.loads(freeze_with())["payload"]
    assert p["mode"]==MODE
    assert p["predictions_ticks"]=={"zero":0,"persistence":100000}
    assert not p["claims"]["external_timestamp_verified"]
    assert freeze_with()==freeze_with()


def test_evaluation_replays_and_keeps_frozen_prediction():
    v=json.loads(evaluated())["payload"]
    assert v["absolute_error_ticks"]=={"zero":50000,"persistence":50000}
    assert v["prior_feature_OI_revision_count"]==1
    assert not v["claims"]["actual_as_issued_verified"]
    assert evaluated()==evaluated()


@pytest.mark.parametrize("now",[ISSUE,ISSUE+timedelta(seconds=1),CREATED-timedelta(days=2)])
def test_no_late_registration_or_pre_capture_registration(now):
    with pytest.raises(ValueError):
        freeze_with(now=now)


def test_wrong_weekly_label():
    with pytest.raises(ValueError):
        freeze_with(s=spec(target_label="2030-02-06"))


def test_unverified_schedule_source():
    with pytest.raises(ValueError):
        freeze_with(s=spec(schedule_source="https://other.example/"))


def test_missing_feature_or_ineligible_prior_date():
    for rows in ([row(EARLY,1000)],[row(EARLY,1000),row(LATEST,1100),row(BASE,1200)]):
        blob=archive(rows)
        with pytest.raises(ValueError):
            freeze_with(blob=blob,rec=receipt(blob,datetime(2030,1,31,tzinfo=UTC)))


def test_unreconciled_feature_rejected():
    blob=archive([row(EARLY,1000),row(LATEST,1100,errors=True)])
    with pytest.raises(ValueError):
        freeze_with(blob=blob,rec=receipt(blob,datetime(2030,1,31,tzinfo=UTC)))


def test_duplicate_row_and_unsafe_member():
    for blob in (archive([row(EARLY,1000),row(EARLY,1000)]),
                 archive([row(EARLY,1000)],name="../FinFutYY.txt")):
        with pytest.raises(ValueError):
            freeze_with(blob=blob,rec=receipt(blob,datetime(2030,1,31,tzinfo=UTC)))


def test_fixture_cannot_be_admitted_as_native():
    blob,rec=prior()
    with pytest.raises(ValueError):
        r.parse_archive(blob,2030,datetime(2030,1,31,tzinfo=UTC),r.LOCAL)


def test_capture_and_packet_pins():
    s=spec()
    blob,rec=prior()
    with pytest.raises(ValueError):
        r.freeze(s,"0"*64,blob,rec,r.hash_bytes(rec),CREATED)
    with pytest.raises(ValueError):
        r.freeze(s,r.hash_bytes(s),blob+b"x",rec,r.hash_bytes(rec),CREATED)


def test_self_consistent_forged_prediction_rejected():
    p=json.loads(freeze_with())["payload"]
    p["predictions_ticks"]["persistence"]=0
    with pytest.raises(ValueError):
        evaluated(packet=r.envelope(p))


def test_outcome_too_early():
    blob,_=outcome()
    with pytest.raises(ValueError):
        evaluated(blob=blob,rec=receipt(blob,RELEASE-timedelta(seconds=1)))


def test_outcome_absent_and_identity_change():
    for rows in ([row(EARLY,1000),row(LATEST,1100),row(BASE,1200)],
                 [row(EARLY,1000),row(LATEST,1100),row(BASE,1200),row(TARGET,1260,units="changed")]):
        blob=archive(rows)
        with pytest.raises(ValueError):
            evaluated(blob=blob,rec=receipt(blob,RELEASE+timedelta(hours=1)))


def test_wrong_scope():
    blob=archive([row(EARLY,1000,scope="Combined")])
    with pytest.raises(ValueError):
        freeze_with(blob=blob,rec=receipt(blob,datetime(2030,1,31,tzinfo=UTC)))


def test_bad_capture_clock_and_future_label():
    blob=archive([row(TARGET,1000)])
    with pytest.raises(ValueError):
        r.parse_archive(blob,2030,datetime(2030,1,31,tzinfo=UTC),MODE)
    with pytest.raises(ValueError):
        r.utc("2030-01-01T00:00:00")


def test_no_overwrite_atomic_packet(tmp_path):
    out=tmp_path/"packet.json"
    packet=freeze_with()
    write_receipt(out,packet)
    with pytest.raises(FileExistsError):
        write_receipt(out,b"changed")
    assert out.read_bytes()==packet

def test_intervening_semiweekly_label_blocks_registration_and_evaluation():
    blob=archive([row(EARLY,1000),row(EARLY+timedelta(days=3),1050),row(LATEST,1100)])
    with pytest.raises(ValueError):
        freeze_with(blob=blob,rec=receipt(blob,datetime(2030,1,31,tzinfo=UTC)))
    blob=archive([row(EARLY,1000),row(LATEST,1100),row(BASE,1200),
                  row(BASE+timedelta(days=3),1230),row(TARGET,1260)])
    with pytest.raises(ValueError):
        evaluated(blob=blob,rec=receipt(blob,RELEASE+timedelta(hours=1)))

def test_implementation_version_commitment_and_replay_block(monkeypatch):
    p=freeze_with()
    obj=json.loads(p)["payload"]
    assert len(obj["implementation_lf_sha256"])==5
    monkeypatch.setattr(r,"implementation_pins",lambda: {"changed":"0"*64})
    with pytest.raises(ValueError):
        evaluated(packet=p)
