"""Explicit local content-addressed proof archive; no network or implicit writes.

The archive persists opt-in synthetic recipe settings and aggregate receipts,
not raw server response bytes. Atomic no-replace links and a cooperating lock
protect against accidental overwrite, not hostile filesystem/process control.
"""
from __future__ import annotations

import hashlib
import os
import re
import stat
import tempfile
from contextlib import contextmanager
from pathlib import Path

from quantai_api.contract import canonical_json
from quantai_api.offline_client import AdmittedContract, ClientContractError
from quantai_api.result_document import MAX_RESULT_ENVELOPE_BYTES, parse_result_envelope, verify_proof_bundle

ARCHIVE_VERSION = "quantai-local-proof-archive-v1"
MAX_ARCHIVE_FILES = 64
MAX_ARCHIVE_BYTES = 8 * 1024 * 1024
MAX_DIRECTORY_ENTRIES = 512
_PREFIX = "quantai-result-"
_LOCK = ".quantai-result-archive.lock"
_HEX = re.compile("[0-9a-f]{64}")
_FILE = re.compile(r"quantai-result-([0-9a-f]{64})\.json")
_SCOPE = (
    "Local opted-in synthetic settings and aggregate proof metadata only; no raw responses or credentials. "
    "Verification checks canonical integrity and admitted contract, not execution authenticity. "
    "No overwrite or automatic pruning/recovery; cooperating writer lock must be resolved manually if abandoned."
)


def _sha(value: dict) -> str:
    return hashlib.sha256(canonical_json(value)).hexdigest()


def _is_link(st) -> bool:
    return stat.S_ISLNK(st.st_mode) or bool(getattr(st,"st_file_attributes",0)
                                           & getattr(stat,"FILE_ATTRIBUTE_REPARSE_POINT",0))


def _identity(st, *, cross=False):
    basic = (st.st_dev,st.st_ino,st.st_size,st.st_mtime_ns)
    # Windows path and descriptor ctime may differ for an unchanged file.
    return basic if cross and os.name=="nt" else (*basic,st.st_ctime_ns)


def _regular(path: Path):
    st = path.lstat()
    if _is_link(st) or not stat.S_ISREG(st.st_mode):
        raise ClientContractError("archive entry is not a regular file")
    return st


class ResultArchive:
    def __init__(self, contract: AdmittedContract, directory: Path) -> None:
        self.contract = contract
        try:
            raw = Path(directory).absolute()
            for path in (*reversed(raw.parents),raw):
                st = path.lstat()
                if _is_link(st) or not stat.S_ISDIR(st.st_mode):
                    raise ClientContractError("archive directory contains unsupported link or entry")
            self.root = raw.resolve(strict=True)
            st = self.root.lstat()
            self._root_id = (st.st_dev,st.st_ino)
        except (OSError,ValueError,RuntimeError):
            raise ClientContractError("existing regular archive directory required") from None

    def _check_root(self) -> None:
        st = self.root.lstat()
        if _is_link(st) or not stat.S_ISDIR(st.st_mode) or (st.st_dev,st.st_ino)!=self._root_id:
            raise ClientContractError("archive directory identity changed")

    def _path(self, digest: str) -> Path:
        if not isinstance(digest,str) or not _HEX.fullmatch(digest):
            raise ClientContractError("invalid archive bundle digest")
        self._check_root()
        return self.root/(_PREFIX+digest+".json")

    def _read(self,digest: str) -> tuple[dict,int,dict]:
        try:
            path = self._path(digest)
            initial = _regular(path)
            if not 0 < initial.st_size <= MAX_RESULT_ENVELOPE_BYTES:
                raise ClientContractError("archive entry exceeds byte bounds")
            flags = os.O_RDONLY|getattr(os,"O_BINARY",0)|getattr(os,"O_NOFOLLOW",0)|getattr(os,"O_NONBLOCK",0)
            with os.fdopen(os.open(path,flags),"rb") as source:
                before=os.fstat(source.fileno())
                if not stat.S_ISREG(before.st_mode) or _identity(initial,cross=True)!=_identity(before,cross=True):
                    raise ClientContractError("archive entry changed before read")
                raw=source.read(MAX_RESULT_ENVELOPE_BYTES+1)
                after=os.fstat(source.fileno())
                self._check_root()
                current=_regular(path)
                if (len(raw)!=before.st_size or len(raw)>MAX_RESULT_ENVELOPE_BYTES
                        or _identity(before)!=_identity(after) or _identity(initial)!=_identity(current)
                        or _identity(after,cross=True)!=_identity(current,cross=True)):
                    raise ClientContractError("archive entry changed during read")
            bundle=parse_result_envelope(raw)
            if canonical_json(bundle)!=raw or bundle.get("bundle_sha256")!=digest:
                raise ClientContractError("archive filename or canonical byte mismatch")
            result=verify_proof_bundle(self.contract,bundle)
            return bundle,len(raw),result
        except (OSError,ValueError,RuntimeError):
            raise ClientContractError("archive entry unavailable or invalid") from None

    def _summary(self,digest:str,size:int,result:dict)->dict:
        receipt=result["receipt"]
        effective=result["effective_representation"]
        return {
            "bundle_sha256":digest,"archive_bytes":size,"contract_sha256":result["contract_sha256"],
            "result_sha256":result["result_sha256"],"recipe_sha256":receipt["recipe_sha256"],
            "method":receipt["method"],"route_template":receipt["route_template"],
            "status_code":receipt["status_code"],"response_sha256":receipt["response_sha256"],
            "response_bytes":receipt["response_bytes"],"effective_representation":effective,
            "conditional_lineage":result["lineage"] is not None,
        }

    def get(self,digest:str,*,include_recipe:bool=False)->dict:
        if type(include_recipe) is not bool:
            raise ClientContractError("invalid archive retrieval mode")
        bundle,size,result=self._read(digest)
        if include_recipe:
            return bundle
        return {"version":ARCHIVE_VERSION,"record":self._summary(digest,size,result),
                "metadata_integrity_verified":True,"raw_response_reverified":False,"scope":_SCOPE}

    def inventory(self)->dict:
        try:
            self._check_root()
            digests=[]
            with os.scandir(self.root) as directory:
                for i,entry in enumerate(directory,1):
                    if i>MAX_DIRECTORY_ENTRIES:
                        raise ClientContractError("archive directory scan exceeds bound")
                    match=_FILE.fullmatch(entry.name)
                    if match:
                        digests.append(match.group(1))
                        if len(digests)>MAX_ARCHIVE_FILES:
                            raise ClientContractError("archive entry count exceeds bound")
                    elif entry.name.startswith(_PREFIX):
                        raise ClientContractError("malformed archive entry filename")
            records=[]
            total=0
            for digest in sorted(digests):
                _,size,result=self._read(digest)
                total+=size
                if total>MAX_ARCHIVE_BYTES:
                    raise ClientContractError("archive total byte limit exceeded")
                records.append(self._summary(digest,size,result))
            self._check_root()
            report={"version":ARCHIVE_VERSION,"contract_sha256":self.contract.schema_sha256,
                    "entry_count":len(records),"archive_bytes":total,"records":records,"scope":_SCOPE}
            return report | {"inventory_sha256":_sha(report)}
        except OSError:
            raise ClientContractError("archive inventory unavailable") from None

    @contextmanager
    def _writer(self):
        self._check_root()
        lock=self.root/_LOCK
        try:
            fd=os.open(lock,os.O_WRONLY|os.O_CREAT|os.O_EXCL|getattr(os,"O_BINARY",0),0o600)
        except OSError:
            raise ClientContractError("archive writer lock unavailable; no automatic lock recovery") from None
        with os.fdopen(fd,"wb") as handle:
            owned=os.fstat(handle.fileno())
            try:
                yield
            finally:
                # Delete only our own lock after checking its path/identity.
                # Windows cannot reliably unlink while file descriptor open.
                handle.close()
                self._check_root()
                current=_regular(lock)
                if _identity(current,cross=True)!=_identity(owned,cross=True):
                    raise ClientContractError("archive writer lock identity changed")
                lock.unlink()

    def store(self,bundle:dict,*,include_recipe:bool=False)->dict:
        if include_recipe is not True:
            raise ClientContractError("archive persistence requires explicit synthetic settings opt-in")
        result=verify_proof_bundle(self.contract,bundle)
        raw=canonical_json(bundle)
        digest=bundle["bundle_sha256"]
        if not 0<len(raw)<=MAX_RESULT_ENVELOPE_BYTES:
            raise ClientContractError("archive entry exceeds byte bounds")
        try:
            target=self._path(digest)
            with self._writer():
                inventory=self.inventory()
                if any(record["bundle_sha256"]==digest for record in inventory["records"]):
                    existing,_,_=self._read(digest)
                    if canonical_json(existing)!=raw:
                        raise ClientContractError("archive digest collision or mismatched existing bytes")
                    created=False
                else:
                    if (inventory["entry_count"]>=MAX_ARCHIVE_FILES or
                            inventory["archive_bytes"]+len(raw)>MAX_ARCHIVE_BYTES):
                        raise ClientContractError("archive capacity exceeded")
                    temp=None
                    owned=None
                    try:
                        with tempfile.NamedTemporaryFile(prefix=".quantai-proof-",suffix=".tmp",
                                                         dir=self.root,delete=False) as handle:
                            temp=Path(handle.name)
                            owned=os.fstat(handle.fileno())
                            handle.write(raw)
                            handle.flush()
                            os.fsync(handle.fileno())
                            owned=os.fstat(handle.fileno())
                        self._check_root()
                        if _identity(_regular(temp),cross=True)!=_identity(owned,cross=True):
                            raise ClientContractError("archive temporary identity changed")
                        # Atomic no-overwrite publication on supporting filesystems.
                        # No rename/replace fallback: unsupported hard links fail closed.
                        os.link(temp,target)
                        created=True
                    finally:
                        if temp is not None:
                            self._check_root()
                            current=_regular(temp)
                            # Hard-link creation changes ctime/link count on POSIX;
                            # cleanup checks ownership identity, not mutable metadata.
                            if owned is None or (current.st_dev,current.st_ino)!=(owned.st_dev,owned.st_ino):
                                raise ClientContractError("archive temporary identity changed; no automatic deletion")
                            temp.unlink()
                    saved,_,_=self._read(digest)
                    if canonical_json(saved)!=raw:
                        raise ClientContractError("archive readback mismatch")
            return {"version":ARCHIVE_VERSION,"created":created,"record":self._summary(digest,len(raw),result),
                    "metadata_integrity_verified":True,"scope":_SCOPE}
        except OSError:
            raise ClientContractError("archive publication failed without overwrite fallback") from None
