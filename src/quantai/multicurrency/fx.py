"""Observed-clock FX selection with explicit reciprocal and fixed-anchor cross."""
from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction

from .model import Fixture, Rate, age, rational


@dataclass(frozen=True, slots=True)
class Edge:
    source: str
    target: str
    source_direction: str
    rate: Fraction
    event_at: str
    observed_at: str
    age_seconds: int


@dataclass(frozen=True, slots=True)
class Conversion:
    route: str
    rate: Fraction | None
    edges: tuple[Edge, ...]
    alternate_rate: Fraction | None = None

    def document(self):
        return {"route":self.route, "major_rate":rational(self.rate),
                "alternate_fixed_anchor_major_rate":rational(self.alternate_rate),
                "direct_minus_anchor_major_rate":rational(self.rate-self.alternate_rate)
                if self.rate is not None and self.alternate_rate is not None else None,
                "edges":[{"from_currency":e.source, "to_currency":e.target,
                          "source_direction":e.source_direction, "major_rate":rational(e.rate),
                          "event_at":e.event_at, "observed_at":e.observed_at,
                          "age_seconds":e.age_seconds} for e in self.edges]}


def _latest(fixture: Fixture, source: str, target: str, at: str) -> Rate | None:
    key = {source, target}
    eligible = (v for v in fixture.rates if {v.from_currency,v.to_currency} == key
                and v.observed_at <= at)
    return max(eligible, key=lambda v:v.observed_at, default=None)


def _edge(fixture, source, target, at):
    rate = _latest(fixture, source, target, at)
    if rate is None:
        return None
    elapsed = age(at, rate.event_at)
    if not 0 <= elapsed <= fixture.max_fx_age_seconds:
        return None
    forward = rate.from_currency == source
    return Edge(source, target, "as-published" if forward else "reciprocal",
                rate.rate if forward else 1/rate.rate, rate.event_at, rate.observed_at, elapsed)


def conversion(fixture: Fixture, source: str, at: str) -> Conversion:
    """Exact rate: base major units per source major unit.

    Prefer a fresh direct edge; otherwise use only the declared anchor with
    two fresh observed edges. No arbitrary graph path or hindsight selection.
    """
    age(at, at)
    declared = {v.code for v in fixture.currencies}
    if source not in declared:
        raise ValueError("unknown source currency")
    target = fixture.base_currency
    if source == target:
        return Conversion("identity", Fraction(1), ())
    direct = _edge(fixture, source, target, at)
    anchor = fixture.anchor_currency
    cross = ()
    if anchor not in {source,target}:
        first, second = _edge(fixture, source, anchor, at), _edge(fixture, anchor, target, at)
        if first is not None and second is not None:
            cross = (first,second)
    if direct is not None:
        return Conversion("direct", direct.rate, (direct,), cross[0].rate*cross[1].rate if cross else None)
    if cross:
        return Conversion("fixed-anchor", cross[0].rate*cross[1].rate, cross)
    return Conversion("missing-or-stale", None, ())


def minor_factor(fixture: Fixture, source: str, result: Conversion) -> Fraction | None:
    if result.rate is None:
        return None
    digits = {v.code:v.minor_digits for v in fixture.currencies}
    return result.rate * Fraction(10**digits[fixture.base_currency], 10**digits[source])
