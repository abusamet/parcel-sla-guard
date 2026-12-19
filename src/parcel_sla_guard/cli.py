# SPDX-License-Identifier: MIT
# Author: Abu Samet Ibna Haque
from __future__ import annotations
import argparse, sys
from .core import SlaConfig, analyze_csv, render_report, to_json

def main(argv=None)->int:
    p=argparse.ArgumentParser(prog="parcel-sla-guard",
        description="Find overdue, stuck and at-risk courier parcels from a CSV export.")
    p.add_argument("csv",help="CSV with parcel_id, courier, zone, dispatched_at, status columns")
    p.add_argument("--as-of",help="Report date YYYY-MM-DD (default: today)")
    p.add_argument("--lang",choices=["en","bn"],default="en")
    p.add_argument("--format",choices=["text","json"],default="text")
    p.add_argument("--stuck-hours",type=float,default=48.0,help="No-update hours before a parcel counts as stuck")
    p.add_argument("--strict",action="store_true",help="Exit 2 when any parcel is overdue or stuck")
    a=p.parse_args(argv)
    try:
        report=analyze_csv(a.csv,as_of=a.as_of,config=SlaConfig(stuck_after_hours=a.stuck_hours))
    except (ValueError,OSError) as e:
        print(f"error: {e}",file=sys.stderr); return 1
    print(to_json(report) if a.format=="json" else render_report(report,a.lang))
    bad=sum(report["by_category"].get(c,0) for c in ("overdue","return_overdue","stuck"))
    return 2 if (a.strict and bad) else 0

if __name__=="__main__":
    raise SystemExit(main())
