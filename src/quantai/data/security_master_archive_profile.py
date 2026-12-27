"""Aggregate observed symbol ambiguity in local historical index snapshot archives.

Detect possible normalization collisions and re-entries. Do not infer issuer identity,
IPO/delistings, share class, exact publication timing, or source rights.
"""
from __future__ import annotations

import csv
import hashlib
import io
import re
from collections import Counter, defaultdict
from datetime import date

MAX_BYTES = 16_000_000
MAX_SNAPSHOTS = 20_000
MAX_SYMBOLS_PER_SNAPSHOT = 2000


def _fold(symbol):
    return re.sub(r"[^A-Z0-9]", "", symbol.upper())


def profile(raw: bytes) -> dict:
    if type(raw) is not bytes or not 0 < len(raw) <= MAX_BYTES:
        raise ValueError("bounded native CSV required")
    reader = csv.DictReader(io.StringIO(raw.decode("utf-8-sig")))
    if reader.fieldnames != ["date", "tickers"]:
        raise ValueError("exact ticker snapshot header required")
    snapshots = {}
    physical = []
    labels = set()
    for row in reader:
        if len(snapshots) >= MAX_SNAPSHOTS or set(row) != {"date", "tickers"}:
            raise ValueError("snapshot bound/shape")
        d = date.fromisoformat(row["date"])
        if d.isoformat() != row["date"] or d in snapshots:
            raise ValueError("duplicate/noncanonical date")
        tokens = row["tickers"].split(",")
        if (not 1 <= len(tokens) <= MAX_SYMBOLS_PER_SNAPSHOT
                or any(not t or len(t) > 64 or not t.isascii() or t != t.strip() or not t.isprintable()
                       or not _fold(t) for t in tokens) or len(tokens) != len(set(tokens))):
            raise ValueError("invalid native ticker set")
        members = set(tokens)
        snapshots[d] = members
        physical.append(d)
        labels.update(members)
    if not snapshots:
        raise ValueError("no snapshots")
    groups = defaultdict(set)
    for label in labels:
        groups[_fold(label)].add(label)
    collisions = {key: names for key, names in groups.items() if len(names) > 1}
    overlaps = set()
    collision_dates = 0
    max_collision_group = 0
    max_collision_groups_per_snapshot = 0
    spells = Counter()
    prior = set()
    ordered = sorted(snapshots)
    for d in ordered:
        members = snapshots[d]
        spells.update(members - prior)
        prior = members
        simultaneous = {key for key, names in collisions.items() if len(names & members) > 1}
        if simultaneous:
            collision_dates += 1
            overlaps.update(simultaneous)
            max_collision_groups_per_snapshot = max(max_collision_groups_per_snapshot, len(simultaneous))
            max_collision_group = max(max_collision_group, max(len(collisions[k] & members) for k in simultaneous))
    return {"schema": "quantai-index-symbol-archive-profile-v1",
            "input_sha256": hashlib.sha256(raw).hexdigest(),
            "input_bytes": len(raw), "source_columns": reader.fieldnames,
            "physical_order_chronological": physical == ordered, "snapshot_count": len(ordered),
            "first_native_snapshot": ordered[0].isoformat(), "last_native_snapshot": ordered[-1].isoformat(),
            "distinct_native_symbol_spellings": len(labels),
            "symbols_with_non_alphanumeric_or_lowercase": sum(t != _fold(t) for t in labels),
            "folded_alias_groups_with_multiple_distinct_spellings": len(collisions),
            "native_symbols_in_folded_collision_groups": sum(map(len, collisions.values())),
            "collision_groups_cooccurring_on_at_least_one_native_snapshot": len(overlaps),
            "native_snapshots_with_simultaneous_folded_collision": collision_dates,
            "largest_simultaneous_alias_group": max_collision_group,
            "max_simultaneous_collision_groups_per_snapshot": max_collision_groups_per_snapshot,
            "native_symbol_spell_count": sum(spells.values()),
            "symbol_spellings_with_reentry": sum(v > 1 for v in spells.values()),
            "max_observed_membership_spells_for_one_symbol": max(spells.values()),
            "known_missing_fields": ["issuer_id", "security_id", "share_class_code", "venue",
                                     "listing_time", "source_publication_time", "source_observation_time"],
            "claims": {"source_issuer_ids_verified": False, "symbol_alias_equivalence_verified": False,
                       "listing_dates_verified": False, "historical_as_issued_membership": False,
                       "commercial_rights_verified": False, "individual_symbols_exported": False},
            "scope": "local unverified native snapshots; ASCII upper/alphanumeric folding is a deliberately "
                     "lossy hypothetical alias rule, never used to map securities. Re-entry means membership "
                     "spell only, not relisting or issuer change."}
