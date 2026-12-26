"""Explicit local pinned checkpoint and continuation receipt I/O."""
from __future__ import annotations

import hashlib
import os
from pathlib import Path

from quantai.paper.journal import _checked_local_path, read_bounded
from quantai.quote_stream.model import strict_json

from .core import (
    MAX_CHECKPOINT_BYTES,
    MAX_CONTINUATION_BYTES,
    checkpoint_bytes,
    continuation_bytes,
    validate_checkpoint,
)


def load_checkpoint(path:Path,expected_sha256:str):
    raw=read_bounded(path,MAX_CHECKPOINT_BYTES)
    if hashlib.sha256(raw).hexdigest()!=expected_sha256:
        raise ValueError("checkpoint differs from independent file SHA-256 pin")
    saved=validate_checkpoint(strict_json(raw,maximum=MAX_CHECKPOINT_BYTES))
    if checkpoint_bytes(saved)!=raw:
        raise ValueError("checkpoint file is not exact canonical representation")
    return saved


def write_new(path:Path,data:bytes,*,maximum:int):
    if type(data) is not bytes or not 0<len(data)<=maximum:
        raise ValueError("invalid bounded output")
    path=_checked_local_path(path,exists=False)
    with path.open("xb") as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())
    # Never delete or truncate a partial output automatically; caller can
    # inspect a failed file and choose a fresh path.
    if read_bounded(path,maximum)!=data:
        raise ValueError("local output readback mismatch")
    return hashlib.sha256(data).hexdigest()


def verify_continuation(path:Path,expected_pin:str,recomputed):
    raw=read_bounded(path,MAX_CONTINUATION_BYTES)
    if hashlib.sha256(raw).hexdigest()!=expected_pin:
        raise ValueError("continuation file differs from independent SHA-256 pin")
    if raw!=continuation_bytes(recomputed):
        raise ValueError("continuation differs from independent exact recomposition")
    return strict_json(raw,maximum=MAX_CONTINUATION_BYTES)
