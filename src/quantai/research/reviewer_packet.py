"""Deterministic public reviewer packet with exact historical claim-source bytes.

A packet may be independently hash-pinned and checked without a Git checkout.
It carries public documentation/aggregate evidence, never raw market rows, weights,
credentials, test logs or operational artifacts. Verification is documentary only.
"""
from __future__ import annotations

import io
import json
import zipfile
from pathlib import Path, PurePosixPath

from quantai.research.claim_ledger import CLAIMS, sha
from quantai.research.claim_ledger import SCOPE as CLAIM_SCOPE
from quantai.research.claim_ledger import encode as claim_encode
from quantai.research.dependency_inventory import property_dict, validate_inventory
from quantai.research.evidence_bundle import FINGERPRINT, REVISION, _strict_json
from quantai.research.npm_lock_audit import git_blob
from quantai.research.registered_graph_summary import validate_summary

SCOPE="public reviewer packet: exact documentary and aggregate arithmetic evidence; not raw measurement verification, independent replication, prospective skill, full build SBOM or legal clearance"
MAX_ENTRY=4*1024*1024
MAX_TOTAL=16*1024*1024
MANIFEST="packet_manifest.json"
REGISTRY="reports/research_claim_registry.json"
GRAPH="reports/registered_graph_replay_summary.json"
INVENTORY="reports/dependency_inventory_cdx.json"
PUBLIC_RECEIPT="reports/public_artifact_receipt.json"
CURRENT_DOCS={"README.md","DATASETS.md","reports/preregistration.md","reports/paper.md","reports/research_evidence_revision.md","reports/extension_720_milestones.md",REGISTRY,GRAPH,INVENTORY,PUBLIC_RECEIPT}
PINNED_DOCS={spec[2] for spec in CLAIMS}
DEP_DOCS={"requirements.lock":"quantai:python_lock_sha256","pyproject.toml":"quantai:python_project_sha256",
          "apps/web/package-lock.json":"quantai:npm_lock_sha256","apps/web/package.json":"quantai:npm_project_sha256"}
EXPECTED_FILES=CURRENT_DOCS|{f"pinned-source/{p}" for p in PINNED_DOCS}|{f"dependency-source/{p}" for p in DEP_DOCS}


def require(condition,message):
    if not condition:
        raise ValueError(message)


def encode(value):
    return json.dumps(value,indent=2,sort_keys=True,ensure_ascii=True,allow_nan=False).encode()+b"\n"


def registry_check(registry,files):
    require(isinstance(registry,dict) and set(registry)=={"schema","scope","revision","claim_count","evidence_classes","claims","content_sha256"},"unexpected claim ledger shape")
    body={k:v for k,v in registry.items() if k!="content_sha256"}
    require(registry["schema"]=="quantai-research-claim-ledger-v1" and registry["scope"]==CLAIM_SCOPE
            and isinstance(registry["revision"],str) and REVISION.fullmatch(registry["revision"])
            and registry["content_sha256"]==sha(claim_encode(body)),"claim ledger internal digest or scope mismatch")
    require(registry["claim_count"]==len(CLAIMS) and isinstance(registry["claims"],list) and len(registry["claims"])==len(CLAIMS)
            and registry["evidence_classes"]==sorted({x[1] for x in CLAIMS}),"claim count/classes mismatch")
    for recorded,spec in zip(registry["claims"],CLAIMS,strict=True):
        ident,category,path,needles,summary,limit=spec
        require(isinstance(recorded,dict) and set(recorded)=={"id","evidence_class","source_path","source_blob_sha256","anchors","summary","limit"},"claim fields mismatch")
        require((recorded["id"],recorded["evidence_class"],recorded["source_path"],recorded["summary"],recorded["limit"])==(ident,category,path,summary,limit),"curated claim definition mismatch")
        blob=files[f"pinned-source/{path}"]
        require(sha(blob)==recorded["source_blob_sha256"],"historical claim-source blob digest mismatch")
        lines=blob.decode("utf-8-sig").splitlines()
        require(len(recorded["anchors"])==len(needles),"claim anchor count mismatch")
        for anchor,needle in zip(recorded["anchors"],needles,strict=True):
            matches=[(i,line) for i,line in enumerate(lines,1) if needle in line]
            require(len(matches)==1,"claim anchor missing or ambiguous in packet")
            i,line=matches[0]
            require(anchor=={"anchor":needle,"line":i,"line_sha256":sha(line.encode("utf-8"))},"claim anchor exact line mismatch")


def build_manifest(packet_revision,files):
    require(isinstance(packet_revision,str) and REVISION.fullmatch(packet_revision),"exact packet revision required")
    require(set(files)==EXPECTED_FILES and all(0<len(v)<=MAX_ENTRY for v in files.values()) and sum(map(len,files.values()))<=MAX_TOTAL,"unexpected/missing or oversized packet content")
    reg=_strict_json(files[REGISTRY])
    registry_check(reg,files)
    graph=validate_summary(_strict_json(files[GRAPH]))
    inventory=_strict_json(files[INVENTORY])
    dependency=validate_inventory(inventory)
    props=property_dict(inventory["metadata"]["properties"])
    for path,key in DEP_DOCS.items():
        require(sha(files[f"dependency-source/{path}"])==props[key],f"dependency-source byte hash mismatch: {path}")
    historical=_strict_json(files[PUBLIC_RECEIPT])
    require(isinstance(historical.get("snapshot_sha256"),str) and FINGERPRINT.fullmatch(historical["snapshot_sha256"])
            and historical.get("file_count")==323,"historical receipt mismatch")
    return {"schema":"quantai-public-review-packet-v1","scope":SCOPE,"packet_revision":packet_revision,
            "claim_revision":reg["revision"],"claim_count":reg["claim_count"],"claim_ledger_sha256":sha(files[REGISTRY]),
            "graph_summary_sha256":sha(files[GRAPH]),"graph_registered_pairs":graph["registered_pairs"],
            "dependency_inventory_sha256":sha(files[INVENTORY]),"dependency_source_revision":dependency["revision"],
            "dependency_components":dependency["components"],"historical_public_artifact_snapshot_sha256":historical["snapshot_sha256"],
            "files":{p:{"bytes":len(v),"sha256":sha(v)} for p,v in sorted(files.items())}}


def build_packet(repo,revision):
    repo=Path(repo)
    files={p:git_blob(repo,revision,p) for p in sorted(CURRENT_DOCS)}
    reg=_strict_json(files[REGISTRY])
    invent=validate_inventory(_strict_json(files[INVENTORY]))
    for name in sorted(PINNED_DOCS):
        files[f"pinned-source/{name}"]=git_blob(repo,reg["revision"],name)
    for name in sorted(DEP_DOCS):
        files[f"dependency-source/{name}"]=git_blob(repo,invent["revision"],name)
    manifest=build_manifest(revision,files)
    out=io.BytesIO()
    with zipfile.ZipFile(out,"w",compression=zipfile.ZIP_STORED) as archive:
        for name,blob in sorted({**files,MANIFEST:encode(manifest)}.items()):
            info=zipfile.ZipInfo(name,date_time=(1980,1,1,0,0,0))
            info.compress_type=zipfile.ZIP_STORED
            info.create_system=3
            info.external_attr=0o100644<<16
            archive.writestr(info,blob)
    data=out.getvalue()
    verify_packet(data,expected_sha256=sha(data))
    return data


def verify_packet(data,*,expected_sha256):
    require(isinstance(expected_sha256,str) and FINGERPRINT.fullmatch(expected_sha256) and sha(data)==expected_sha256,"independently pinned packet digest mismatch")
    require(0<len(data)<=MAX_TOTAL+MAX_ENTRY,"packet byte size bound")
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            items=archive.infolist()
            names=[i.filename for i in items]
            require(len(names)==len(set(names)) and set(names)==EXPECTED_FILES|{MANIFEST},"unexpected or duplicate packet entry")
            for item in items:
                path=PurePosixPath(item.filename)
                require(not path.is_absolute() and "\\" not in item.filename and all(x not in {"",".",".."} for x in item.filename.split("/"))
                        and item.create_system==3 and (item.external_attr>>16)==0o100644 and item.compress_type==zipfile.ZIP_STORED
                        and 0<item.file_size<=MAX_ENTRY and item.file_size==item.compress_size and not item.flag_bits&1,"unsafe packet entry")
            require(sum(i.file_size for i in items)<=MAX_TOTAL+MAX_ENTRY,"packet extraction size bound")
            manifest=_strict_json(archive.read(MANIFEST))
            files={name:archive.read(name) for name in names if name!=MANIFEST}
    except zipfile.BadZipFile as exc:
        raise ValueError("invalid packet ZIP") from exc
    require(isinstance(manifest,dict),"invalid packet manifest")
    expected=build_manifest(manifest.get("packet_revision"),files)
    require(manifest==expected,"packet manifest metadata differs")
    return {"verified":True,"packet_revision":expected["packet_revision"],"claim_revision":expected["claim_revision"],
            "claims":expected["claim_count"],"files":len(expected["files"]),"registered_pairs":expected["graph_registered_pairs"],
            "dependency_components":expected["dependency_components"],"sha256":sha(data),"bytes":len(data),"scope":SCOPE}


def verify_packet_file(path,*,expected_sha256):
    path=Path(path)
    require(path.is_file() and not path.is_symlink() and 0<path.stat().st_size<=MAX_TOTAL+MAX_ENTRY,"invalid packet path or size")
    return verify_packet(path.read_bytes(),expected_sha256=expected_sha256)
