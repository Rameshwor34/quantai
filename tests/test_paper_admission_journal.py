"""Immutable local generated journal process-interruption and corruption checks."""
from __future__ import annotations

import hashlib
import subprocess
import sys
from pathlib import Path

import pytest

from quantai.paper_admission_journal.journal import (
    append,
    create,
    expected_segments,
    fork_torn,
    prepare,
    recover,
    tip,
    verify,
)
from quantai.paper_admission_journal.replay import advance, anchor, load_inputs, receipt_bytes, verify_receipt

ROOT=Path(__file__).resolve().parents[1]
F=ROOT/"scripts"/"fixtures"
P="94f9aa7ba978036179d77e03150e25724b4dde80ec1378cc80b16d5f34426c55"


@pytest.fixture(scope="module")
def inputs():
    return load_inputs(F/"paper_admission_journal_plan.json",P,F/"paper_admission_fence.json")


@pytest.fixture
def prefix(tmp_path,inputs):
    p=tmp_path/"journal"
    plan,_,data,fp=inputs
    create(p,data,fp)
    advance(p,inputs,0,6)
    return p,plan,data,fp


def test_genesis_and_exact_anchor(prefix):
    p,plan,data,fp=prefix
    state=verify(p,data,fp,6,anchor(plan,6))
    assert state["committed_ordinal"]==6 and state["pending_status"] is None
    assert state["actual_order_authorized"] is False
    with pytest.raises(ValueError,match="anchor differs"):
        verify(p,data,fp,0,anchor(plan,0))


def test_prepare_does_not_advance_committed_anchor(prefix):
    p,plan,data,fp=prefix
    a=prepare(p,data,fp,6,anchor(plan,6))
    assert a["pending_status"]=="exact_prepared_unpublished"
    assert a["committed_ordinal"]==6
    assert not (p/"000007.record").exists()
    with pytest.raises(ValueError,match="fresh next"):
        prepare(p,data,fp,6,anchor(plan,6))
    with pytest.raises(ValueError,match="candidate anchor"):
        recover(p,data,fp,6,anchor(plan,6),"0"*64)
    result=recover(p,data,fp,6,anchor(plan,6),anchor(plan,7))
    assert result["committed_ordinal"]==7
    with pytest.raises(ValueError,match="anchor differs"):
        recover(p,data,fp,6,anchor(plan,6),anchor(plan,7))


def test_torn_preparation_is_not_repaired_in_place(prefix,tmp_path):
    p,plan,data,fp=prefix
    torn=p/"000007.prepare"
    torn.write_bytes(b'{"partial":')
    state=verify(p,data,fp,6,anchor(plan,6))
    assert state["pending_status"]=="torn_or_wrong_prepared_unpublished"
    with pytest.raises(ValueError,match="no exact prepared"):
        recover(p,data,fp,6,anchor(plan,6),anchor(plan,7))
    target=tmp_path/"recovery"
    rebuilt=fork_torn(p,target,data,fp,6,anchor(plan,6))
    assert rebuilt["registry_state_sha256"]==state["registry_state_sha256"]
    assert torn.read_bytes()==b'{"partial":'
    assert verify(p,data,fp,6,anchor(plan,6))==state
    assert append(target,data,fp,6,anchor(plan,6),anchor(plan,7))["committed_ordinal"]==7


def test_committed_tamper_and_torn_tail_refused(prefix):
    p,plan,data,fp=prefix
    file=p/"000006.record"
    file.write_bytes(file.read_bytes()[:-2])
    with pytest.raises(ValueError,match="committed segment"):
        verify(p,data,fp,6,anchor(plan,6))


def test_whole_tail_removal_detected_by_external_anchor(prefix):
    p,plan,data,fp=prefix
    (p/"000006.record").unlink()
    (p/"000006.prepare").unlink()
    with pytest.raises(ValueError,match="anchor differs"):
        verify(p,data,fp,6,anchor(plan,6))


def test_duplicate_earlier_event_not_valid_next(prefix):
    p,plan,data,fp=prefix
    (p/"000007.prepare").write_bytes((p/"000005.prepare").read_bytes())
    assert verify(p,data,fp,6,anchor(plan,6))["pending_status"]=="torn_or_wrong_prepared_unpublished"
    with pytest.raises(ValueError,match="no exact prepared"):
        recover(p,data,fp,6,anchor(plan,6),anchor(plan,7))


def test_copy_not_atomic_publication_link(prefix):
    p,plan,data,fp=prefix
    q=p/"000006.record"
    raw=q.read_bytes()
    q.unlink()
    q.write_bytes(raw)
    with pytest.raises(ValueError,match="not linked"):
        verify(p,data,fp,6,anchor(plan,6))


def test_unexpected_entries_fail_closed(prefix):
    p,plan,data,fp=prefix
    (p/"unexpected.txt").write_text("fixture")
    with pytest.raises(ValueError,match="unexpected"):
        verify(p,data,fp,6,anchor(plan,6))


def test_independent_expected_next_tip_refused_before_write(prefix):
    p,plan,data,fp=prefix
    with pytest.raises(ValueError,match="next anchor"):
        append(p,data,fp,6,anchor(plan,6),"0"*64)
    assert not (p/"000007.prepare").exists()


def test_genesis_exclusive_create_and_fork_target(prefix):
    p,plan,data,fp=prefix
    with pytest.raises(FileExistsError):
        create(p,data,fp)
    (p/"000007.prepare").write_bytes(b'torn')
    with pytest.raises(ValueError,match="within source"):
        fork_torn(p,p,data,fp,6,anchor(plan,6))
    with pytest.raises(ValueError,match="within source"):
        fork_torn(p,p/"nested",data,fp,6,anchor(plan,6))


def test_separate_process_prepare_recover_and_stale_retry(tmp_path):
    p=tmp_path/"process-journal"
    script=ROOT/"scripts"/"audit_paper_admission_journal.py"
    common=["--plan",str(F/"paper_admission_journal_plan.json"),"--expected-plan-sha256",P,
            "--fixture",str(F/"paper_admission_fence.json"),"--journal",str(p)]
    def cmd(action,*args):
        return subprocess.run([sys.executable,"-I","-B",str(script),action,*common,*args],capture_output=True,text=True,check=False)
    assert cmd("create").returncode==0
    assert cmd("advance","--ordinal","0","--target-ordinal","6").returncode==0
    # One process exits after preparation, next process publishes exactly that file.
    code=("import os,sys; from pathlib import Path; sys.path.insert(0,sys.argv[1]); "
          "from quantai.paper_admission_journal.replay import load_inputs,anchor; "
          "from quantai.paper_admission_journal.journal import prepare; "
          "p,_,d,f=load_inputs(Path(sys.argv[2]),sys.argv[3],Path(sys.argv[4])); "
          "prepare(Path(sys.argv[5]),d,f,6,anchor(p,6)); os._exit(73)")
    interrupted=subprocess.run([sys.executable,"-I","-B","-c",code,str(ROOT/"src"),
                                str(F/"paper_admission_journal_plan.json"),P,str(F/"paper_admission_fence.json"),str(p)],
                               capture_output=True,check=False)
    assert interrupted.returncode==73
    assert not (p/"000007.record").exists()
    assert cmd("recover","--ordinal","6").returncode==0
    assert cmd("recover","--ordinal","6").returncode!=0
    assert cmd("verify","--ordinal","7").returncode==0


def test_final_receipts_match_and_are_redacted(tmp_path,inputs):
    plan,_,data,fp=inputs
    a,b=(tmp_path/k for k in ("journal-a","journal-b"))
    for p in (a,b):
        create(p,data,fp)
        advance(p,inputs,0,33)
    raw=receipt_bytes(a,inputs,33)
    assert raw==receipt_bytes(b,inputs,33)
    assert b"client-a" not in raw and b"intent-a" not in raw
    file=tmp_path/"receipt.json"
    file.write_bytes(raw)
    pin=hashlib.sha256(raw).hexdigest()
    result=verify_receipt(file,pin,b,inputs,33)
    assert result["journal_state"]["tip_sha256"]==tip(expected_segments(data,fp)[-1])
    assert result["actual_order_authorized"] is False
    file.write_bytes(raw.replace(b"actual_order_authorized",b"actual_order_allowed"))
    with pytest.raises(ValueError,match="exact live verification"):
        verify_receipt(file,hashlib.sha256(file.read_bytes()).hexdigest(),a,inputs,33)
