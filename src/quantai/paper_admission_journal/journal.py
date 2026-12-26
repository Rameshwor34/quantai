"""Immutable local segments with explicit independently retained high-water anchor."""
from __future__ import annotations

import hashlib
import os
import re
import stat

from quantai.paper.journal import _checked_local_path, read_bounded
from quantai.paper_admission_fence.model import parse_fixture
from quantai.paper_admission_fence.registry import Registry
from quantai.quote_stream.model import bounded_int, canonical, sha

MAX_SEGMENT=32*1024
NAME=re.compile(r"([0-9]{6})\.(prepare|record)\Z")


def frame(value):
    raw=canonical(value)+b"\n"
    if len(raw)>MAX_SEGMENT:
        raise ValueError("journal segment exceeds bound")
    return raw


def expected_segments(data,fixture_pin):
    parse_fixture(data)
    if hashlib.sha256(frame_fixture(data)).hexdigest()!=fixture_pin:
        raise ValueError("independently pinned fixture differs")
    head={"schema":"quantai.generated-admission-journal.header.v1","fixture_file_sha256":fixture_pin,
          "scope_id":data["scope_id"],"mode":"generated-identity-only"}
    segments=[head]
    tip=sha(head)
    registry=Registry(data["max_evidence_age_seconds"])
    for event in data["events"]:
        record=registry.apply(event)
        body={"schema":"quantai.generated-admission-journal.record.v1","ordinal":event["ordinal"],
              "previous_sha256":tip,"event":event,"registry_state_sha256":record["state_sha256"],
              "observed_result_sha256":sha(record)}
        tip=sha(body)
        segments.append({**body,"record_sha256":tip})
    return segments


def frame_fixture(data):
    return canonical(data)+b"\n"


def tip(segment):
    return segment.get("record_sha256",sha(segment))


def local_directory(path,exists):
    p=_checked_local_path(path,exists=False)
    if exists:
        st=p.lstat()
        if not stat.S_ISDIR(st.st_mode) or stat.S_ISLNK(st.st_mode) or getattr(st,"st_file_attributes",0)&0x400:
            raise ValueError("regular local journal directory required")
    return p


def filename(path,index,suffix):
    return path/f"{index:06d}.{suffix}"


def _scan(path,segments):
    root=local_directory(path,True)
    names={}
    for entry in root.iterdir():
        m=NAME.fullmatch(entry.name)
        if m is None:
            raise ValueError("unexpected journal directory entry")
        index=int(m[1])
        if index>=len(segments) or (index,m[2]) in names:
            raise ValueError("invalid or duplicate journal segment identity")
        names[index,m[2]]=entry
        if len(names)>2*len(segments):
            raise ValueError("journal segment count exceeds bound")
    records=sorted(i for i,k in names if k=="record")
    if not records or records!=list(range(len(records))):
        raise ValueError("missing genesis or noncontiguous committed journal records")
    count=records[-1]
    prepared=sorted(i for i,k in names if k=="prepare")
    if prepared not in (records,records+[count+1]):
        raise ValueError("missing preparation evidence or noncontiguous prepared segment")
    for i in records:
        committed=names[i,"record"]
        preparation=names[i,"prepare"]
        want=frame(segments[i])
        if read_bounded(committed,MAX_SEGMENT)!=want or read_bounded(preparation,MAX_SEGMENT)!=want:
            raise ValueError("committed segment tampered, duplicate, truncated or wrong fixture")
        if not os.path.samestat(committed.lstat(),preparation.lstat()):
            raise ValueError("committed segment not linked to immutable preparation")
    pending=None
    if prepared!=records:
        p=names[count+1,"prepare"]
        # Corrupt/torn pending files are evidence, not repaired in place.
        # _checked_local_path rejects reparse/symlink paths before reading.
        try:
            raw=read_bounded(p,MAX_SEGMENT)
        except ValueError:
            # Nonregular/path substitution must fail closed, not be treated
            # as a recoverable ordinary torn write.
            raise
        pending="exact_prepared_unpublished" if raw==frame(segments[count+1]) else "torn_or_wrong_prepared_unpublished"
    return root,count,pending


def verify(path,data,fixture_pin,count,expected_tip):
    segments=expected_segments(data,fixture_pin)
    bounded_int(count,"expected retained anchor ordinal",0,len(segments)-1)
    root,actual,pending=_scan(path,segments)
    if actual!=count or tip(segments[actual])!=expected_tip:
        raise ValueError("retained high-water anchor differs; possible rollback or later committed publication")
    return {"committed_ordinal":actual,"tip_sha256":expected_tip,"pending_status":pending,
            "fixture_file_sha256":fixture_pin,"registry_state_sha256":None if actual==0 else segments[actual]["registry_state_sha256"],
            "complete":actual==len(segments)-1,"actual_order_authorized":False}


def _prepare(path,value):
    # Exclusive file creation, write/fsync before publication. Never delete or
    # replace a partially written preparation. Explicit fork can preserve it.
    p=_checked_local_path(path,exists=False)
    with p.open("xb") as stream:
        stream.write(frame(value))
        stream.flush()
        os.fsync(stream.fileno())
    if read_bounded(p,MAX_SEGMENT)!=frame(value):
        raise ValueError("preparation readback differs")


def _publish(prepared,committed,value):
    p=_checked_local_path(prepared,exists=True)
    q=_checked_local_path(committed,exists=False)
    if read_bounded(p,MAX_SEGMENT)!=frame(value):
        raise ValueError("prepared segment is torn or wrong")
    # Same-directory hard link: no overwrite, no partially visible committed
    # bytes during ordinary process interruption. No distributed or power-loss
    # durability claim; unsupported filesystems fail closed.
    os.link(p,q)
    if not os.path.samestat(p.lstat(),q.lstat()) or read_bounded(q,MAX_SEGMENT)!=frame(value):
        raise ValueError("committed segment readback differs")


def create(path,data,fixture_pin):
    segments=expected_segments(data,fixture_pin)
    root=local_directory(path,False)
    root.mkdir()
    prep=filename(root,0,"prepare")
    _prepare(prep,segments[0])
    _publish(prep,filename(root,0,"record"),segments[0])
    return verify(root,data,fixture_pin,0,tip(segments[0]))


def prepare(path,data,fixture_pin,count,expected_tip):
    state=verify(path,data,fixture_pin,count,expected_tip)
    if state["complete"] or state["pending_status"] is not None:
        raise ValueError("no fresh next preparation allowed")
    segments=expected_segments(data,fixture_pin)
    root=local_directory(path,True)
    _prepare(filename(root,count+1,"prepare"),segments[count+1])
    checked=verify(root,data,fixture_pin,count,expected_tip)
    if checked["pending_status"]!="exact_prepared_unpublished":
        raise ValueError("next preparation verification differs")
    return {**checked,"prepared_next_tip_sha256":tip(segments[count+1])}


def recover(path,data,fixture_pin,count,expected_tip,expected_next_tip):
    state=verify(path,data,fixture_pin,count,expected_tip)
    segments=expected_segments(data,fixture_pin)
    if (state["pending_status"]!="exact_prepared_unpublished" or state["complete"]
            or tip(segments[count+1])!=expected_next_tip):
        raise ValueError("no exact prepared next segment matching independently retained candidate anchor")
    root=local_directory(path,True)
    _publish(filename(root,count+1,"prepare"),filename(root,count+1,"record"),segments[count+1])
    return verify(root,data,fixture_pin,count+1,expected_next_tip)


def append(path,data,fixture_pin,count,expected_tip,expected_next_tip):
    segments=expected_segments(data,fixture_pin)
    bounded_int(count,"expected retained anchor ordinal",0,len(segments)-1)
    if count>=len(segments)-1 or tip(segments[count+1])!=expected_next_tip:
        raise ValueError("next anchor differs")
    prepare(path,data,fixture_pin,count,expected_tip)
    return recover(path,data,fixture_pin,count,expected_tip,expected_next_tip)


def fork_torn(source,target,data,fixture_pin,count,expected_tip):
    source=local_directory(source,True)
    target=local_directory(target,False)
    if target.is_relative_to(source):
        raise ValueError("recovery target must not be within source journal")
    state=verify(source,data,fixture_pin,count,expected_tip)
    if state["pending_status"]!="torn_or_wrong_prepared_unpublished":
        raise ValueError("fork only from an exact committed prefix with damaged unpublished preparation")
    segments=expected_segments(data,fixture_pin)
    current=create(target,data,fixture_pin)
    for i in range(1,count+1):
        current=append(target,data,fixture_pin,i-1,current["tip_sha256"],tip(segments[i]))
    if current["tip_sha256"]!=expected_tip or current["registry_state_sha256"]!=state["registry_state_sha256"]:
        raise ArithmeticError("reconstructed prefix differs")
    if verify(source,data,fixture_pin,count,expected_tip)!=state:
        raise ValueError("source journal changed during explicit fork")
    return current
