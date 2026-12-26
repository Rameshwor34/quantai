"""Integer threshold policy with explicit fail-closed state and recovery."""
from __future__ import annotations

from dataclasses import dataclass

from quantai.paper.model import integer
from quantai.quote_stream.model import clock


@dataclass(frozen=True,slots=True)
class Limits:
    daily_loss_bps:int
    peak_drawdown_bps:int
    mark_age_seconds:int
    recovery_samples:int

    def __post_init__(self):
        integer(self.daily_loss_bps,"daily loss bps",1,10000)
        integer(self.peak_drawdown_bps,"peak drawdown bps",1,10000)
        integer(self.mark_age_seconds,"mark age seconds",1,3600)
        integer(self.recovery_samples,"recovery observations",2,32)


def breached(reference,nav,bps):
    if type(reference) is not int or reference<=0 or type(nav) is not int or nav<0 or type(bps) is not int or not 1<=bps<=10000:
        raise ValueError("strict nonnegative NAV and positive reference/threshold required")
    return (reference-nav)*10000>=reference*bps


def portfolio_nav(cash,positions,marks):
    """Conservative bid marks in cents per lot; missing held mark means null."""
    integer(cash,"cash",0)
    if not isinstance(positions,dict) or not isinstance(marks,dict) or set(marks)-set(positions):
        raise ValueError("invalid portfolio mark keys")
    total=cash
    missing=[]
    for symbol,qty in sorted(positions.items()):
        integer(qty,"position lots",0)
        mark=marks.get(symbol)
        if mark is not None:
            integer(mark,"bid mark cents",1)
        if qty:
            if mark is None:
                missing.append(symbol)
            else:
                total+=qty*mark
    return (None if missing else total),tuple(missing)


class Breaker:
    """Samples strictly increasing UTC observation clocks. No overrides/reset API."""
    def __init__(self,limits:Limits):
        if type(limits) is not Limits:
            raise ValueError("immutable limits required")
        self.limits=limits
        self.last_ns=None
        self.day=None
        self.day_reference=None
        self.peak=None
        self.loss_latched_day=None
        self.paused=False
        self.recovery=0

    @property
    def allowed(self):
        return self.last_ns is not None and not self.paused and self.loss_latched_day is None

    def observe(self,at,nav,*,pre_nav=...):
        ns,canonical=clock(at)
        if self.last_ns is not None and ns<=self.last_ns:
            raise ValueError("risk observations must be strictly increasing")
        samples=(nav,) if pre_nav is ... else (pre_nav,nav)
        for value in samples:
            if value is not None:
                integer(value,"NAV cents",0)
        day=canonical[:10]
        if day!=self.day:
            self.day=day
            self.day_reference=None
            self.recovery=0
        self.last_ns=ns
        flags=set()
        # Process known pre/post marks in causal order, rather than let a
        # baseline fill hide a pre-action breach. A recovery tick is counted
        # once per clock only if every relevant mark is complete.
        for value in samples:
            if value is None:
                flags.add("missing_marks")
                continue
            if value==0:
                flags.add("zero_nav")
                continue
            if self.day_reference is None:
                self.day_reference=value
            if self.peak is None or value>self.peak:
                self.peak=value
            if breached(self.day_reference,value,self.limits.daily_loss_bps):
                flags.add("daily_loss")
            if breached(self.peak,value,self.limits.peak_drawdown_bps):
                flags.add("peak_drawdown")
        if flags:
            if flags-{"missing_marks"}:
                self.loss_latched_day=day
            self.paused=True
            self.recovery=0
        elif self.loss_latched_day==day:
            flags.add("same_day_latched")
            self.recovery=0
        elif self.paused or self.loss_latched_day is not None:
            self.recovery+=1
            if self.recovery>=self.limits.recovery_samples:
                self.paused=False
                self.loss_latched_day=None
                self.recovery=0
                flags.add("recovered")
            else:
                flags.add("recovery_wait")
        else:
            flags.add("within_limits")
        return {"at_ns":str(ns),"day":day,"nav_cents":nav,"daily_reference_cents":self.day_reference,
                "peak_nav_cents":self.peak,"loss_latched_day":self.loss_latched_day,
                "recovery_count":self.recovery,"allow_next_baseline_intent":self.allowed,"flags":sorted(flags)}
