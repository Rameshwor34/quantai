"""Local full-candidate daily equity count/weight coverage; no public export."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import pandas as pd

from quantai.data.equity_membership_vintage import daily_member_weight_coverage
from quantai.data.manifest import sha256_file
from quantai.data.sp500 import read_history


def pinned(path: Path, expected: str, reader):
    if not path.is_file() or path.is_symlink() or path.stat().st_size>1024**3 or sha256_file(path)!=expected:
        raise ValueError("bounded local source file and matching trusted SHA-256 required")
    value=reader(path)
    if sha256_file(path)!=expected:
        raise ValueError("source changed during read")
    return value


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    for name in ("history","calendar","panel"):
        p.add_argument("--"+name,type=Path,required=True)
        p.add_argument("--"+name+"-sha256",required=True)
    p.add_argument("--calendar-source",required=True)
    p.add_argument("--calendar-date-column",default="date")
    p.add_argument("--calendar-observed-positive-column",
                   help="Optional source-specific positive finite observed value; missing labels are not sessions")
    p.add_argument("--weights",type=Path)
    p.add_argument("--weights-sha256")
    p.add_argument("--weight-basis",choices=["declared_daily_index_weight","declared_daily_replication_proxy"])
    p.add_argument("--local-research-rights-declared",action="store_true")
    a=p.parse_args(argv)
    try:
        if not a.local_research_rights_declared:
            raise ValueError("explicit local research rights declaration required")
        h=pinned(a.history,a.history_sha256,read_history)
        c=pinned(a.calendar,a.calendar_sha256,pd.read_csv)
        if a.calendar_date_column not in c:
            raise ValueError("missing declared calendar date column")
        calendar_input_rows=len(c)
        if a.calendar_observed_positive_column:
            raw=c[a.calendar_observed_positive_column].replace(".",None)
            values=pd.to_numeric(raw,errors="coerce")
            if (raw.notna() & (values.isna() | values.le(0) | values.ge(float("inf")))).any():
                raise ValueError("calendar source observation must be positive finite or explicitly missing")
            c=c[values.notna()]
        dates=pd.DatetimeIndex(pd.to_datetime(c[a.calendar_date_column],errors="raise"))
        # Intentionally require the explicit calendar subset lie inside history;
        # do not silently drop boundary dates or manufacture exchange holidays.
        df=pinned(a.panel,a.panel_sha256,lambda path: pd.read_parquet(path,columns=["date","ticker","close","volume"]))
        df["date"]=pd.to_datetime(df["date"],errors="raise")
        in_calendar=df["date"].isin(dates)
        within_window=df["date"].between(dates.min(),dates.max())
        w=None
        if a.weights is not None or a.weights_sha256 is not None or a.weight_basis is not None:
            if not all((a.weights,a.weights_sha256,a.weight_basis)):
                raise ValueError("weight file, hash and declared basis all required")
            w=pinned(a.weights,a.weights_sha256,lambda path: pd.read_csv(path,dtype={"ticker":str,"weight":str}))
        out=daily_member_weight_coverage(h,dates,df[in_calendar],calendar_source=a.calendar_source,
                                         weight_basis=a.weight_basis,weights=w)
        out.update(calendar_source_rows=calendar_input_rows, calendar_admitted_labels=len(dates),
                   calendar_observed_positive_column=a.calendar_observed_positive_column,
                   panel_rows_excluded_outside_date_window=int((~within_window).sum()),
                   panel_rows_excluded_noncalendar_within_window=int((within_window&~in_calendar).sum()),
                   source_pins={"history":a.history_sha256,"calendar":a.calendar_sha256,"panel":a.panel_sha256,
                                **({"weights":a.weights_sha256} if w is not None else {})},
                   rights_independently_verified=False, public_release_cleared=False)
        print(json.dumps(out,indent=2,allow_nan=False))
    except (ValueError,TypeError,OSError,KeyError) as exc:
        p.error(str(exc))
    return 0


if __name__=="__main__":
    raise SystemExit(main())
