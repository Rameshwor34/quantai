"""Conservative current root-license filename/content indicators, not legal review."""
from __future__ import annotations

import hashlib

ROOT_BASENAMES = frozenset(root+suffix for root in ("license","licence","copying")
                           for suffix in ("",".txt",".md",".rst"))
MAX_ROOT_TEXT = 1024 * 1024
AUTH = {"root_license_grant_verified":False,"data_rights_verified":False,
        "commercial_distribution_authorized":False,"release_authorized":False}


def conventional_root_names(entries):
    return sorted(p for p in entries if "/" not in p and p.casefold() in ROOT_BASENAMES)


def review_root_license(entries, read_candidate):
    """Read only bounded exact-name candidates; expose no license text."""
    names=conventional_root_names(entries)
    lookalikes=sorted(p for p in entries if "/" not in p and p not in names
                      and p.casefold().startswith(("license","licence","copying")))
    rows={}
    for name in names:
        size=entries[name]["bytes"]
        if type(size) is not int or size<0:
            raise ValueError("invalid root license candidate size")
        if size>MAX_ROOT_TEXT:
            rows[name]={"bytes":size,"sha256":None,"content_status":"oversized_not_read"}
            continue
        raw=read_candidate(name)
        if type(raw) is not bytes or len(raw)!=size:
            raise ValueError("root license candidate size differs")
        digest=hashlib.sha256(raw).hexdigest()
        try:
            content=raw.decode("utf-8-sig",errors="strict")
            if any(ord(c)<32 and c not in "\r\n\t" or ord(c)==127 for c in content):
                status="nontext_or_control_bytes"
            elif not content.strip():
                status="empty_or_blank"
            else:
                status="nonblank_utf8_text_unreviewed"
        except UnicodeError:
            status="nontext_or_control_bytes"
        rows[name]={"bytes":size,"sha256":digest,"content_status":status}
    text_candidates=sorted(k for k,row in rows.items() if row["content_status"]=="nonblank_utf8_text_unreviewed")
    if not names:
        status="no_conventional_root_license_candidate"
    elif not text_candidates:
        status="conventional_root_candidates_without_admitted_nonblank_text"
    else:
        status="conventional_root_text_candidates_present_unreviewed"
    warnings=[]
    if not names:
        warnings.append("No conventional root LICENSE/LICENCE/COPYING candidate filename; explicit rights review required.")
    elif not text_candidates:
        warnings.append("Conventional root license candidates contain no admitted bounded nonblank UTF-8 text; explicit rights review required.")
    if lookalikes:
        warnings.append("License-like root filenames outside the conservative exact-name convention are not counted.")
    warnings.extend(["Root filename or nonblank text presence does not verify ownership or an applicable license grant.",
                     "Data-source and derived-material rights remain separate and unverified; no commercial distribution or release authorization."])
    return {"root_license_filename_status":status,"root_candidate_name_present":bool(names),
            "root_text_candidate_present":bool(text_candidates),"candidate_files":rows,
            "nonconventional_root_lookalike_filenames":lookalikes,"nonblank_text_candidates":text_candidates,
            "authorization":dict(AUTH),"warnings":warnings}
