#!/usr/bin/env python3
"""Measure placement -> routing -> DRC on a scratch board, step by step.

Runs the steinmetz tools in order on the active board and takes a
``report.snapshot`` (Fusion's own airwires, routed copper, DRC) between steps:

1. ``start``   - the board as it is;
2. ``placed``  - after ``place.py --only <refs>`` (rotation step ``--rotate``);
3. ``stubs``   - after ``route``: straight routes up to ``--stub-length`` mm;
4. ``bends``   - after ``route --bends`` up to ``--bend-length`` mm
   (0 skips the step).

Prints the snapshots side by side and writes them, with each routing result,
to ``--json``. This **writes to the board** (moves and copper, unsaved), so
``--doc`` is required and must contain ``steinmetz``: scratch boards only.

    python scripts/layout_pipeline.py --doc steinmetz-scratch-a --only "C*" "R*" D1
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import boardapi
import report
import route
from bridge import FusionBridge
from screenshot import capture


def _route_step(bridge, doc, max_length, styles, include_poured):
    def planner(live):
        skip = set(boardapi.hidden_nets(live))
        if not include_poured:
            skip |= boardapi.poured_nets(live)
        return route.plan_stubs(live, max_length, skip_nets=skip, styles=styles)

    res = route.route_rounds(bridge, planner, expect_doc=doc)
    if not res["results"]:
        return {"summary": None, "result": None}
    return {"summary": route.summarize(res), "result": res}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--doc", required=True,
                    help="active document name must contain this; must contain 'steinmetz'")
    ap.add_argument("--only", nargs="+", required=True, metavar="REF",
                    help="parts to place (globs ok); the rest stay fixed")
    ap.add_argument("--rotate", type=float, default=90.0)
    ap.add_argument("--place-args", nargs=argparse.REMAINDER, default=[],
                    help="extra arguments passed to place.py (must come last)")
    ap.add_argument("--stub-length", type=float, default=5.0, metavar="MM")
    ap.add_argument("--bend-length", type=float, default=40.0, metavar="MM",
                    help="longest airwire for the bend-style pass; 0 skips it")
    ap.add_argument("--include-poured", action="store_true")
    ap.add_argument("--json", default=None, metavar="PATH")
    ap.add_argument("--shots", default=None, metavar="PREFIX",
                    help="Fusion-side path prefix for a PNG after each step")
    args = ap.parse_args()
    if "steinmetz" not in args.doc.lower():
        ap.error("--doc must contain 'steinmetz' (scratch boards only)")

    bridge = FusionBridge(timeout=300).connect()
    snaps, steps, times = [], {}, {}

    def snap(label):
        snaps.append(report.snapshot(bridge, label, args.doc))
        if args.shots:
            capture(bridge, f"{args.shots}{len(snaps) - 1}_{label}.png", dpi=200)

    snap("start")
    t = time.monotonic()
    cmd = [sys.executable, str(ROOT / "src" / "place.py"), "--only", *args.only,
           "--rotate", f"{args.rotate:g}", "--doc", args.doc, *args.place_args]
    # The child writes its console encoding (cp1252 on Windows) unless told
    # otherwise, and the placer prints '·': ask it for UTF-8.
    env = {**os.environ, "PYTHONIOENCODING": "utf-8"}
    out = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8",
                         errors="replace", env=env)
    times["place"] = round(time.monotonic() - t, 2)
    steps["place"] = {"returncode": out.returncode, "output": out.stdout[-6000:],
                      "stderr": out.stderr[-2000:]}
    print(out.stdout.rstrip())
    if out.returncode:
        print(out.stderr, file=sys.stderr)
        return out.returncode
    snap("placed")

    t = time.monotonic()
    steps["stubs"] = _route_step(bridge, args.doc, args.stub_length, [route.STRAIGHT],
                                 args.include_poured)
    times["stubs"] = round(time.monotonic() - t, 2)
    snap("stubs")
    if args.bend_length > 0:
        t = time.monotonic()
        steps["bends"] = _route_step(bridge, args.doc, args.bend_length, route.BEND_STYLES,
                                     args.include_poured)
        times["bends"] = round(time.monotonic() - t, 2)
        snap("bends")

    print()
    for line in report.table(snaps):
        print(line)
    for name in ("stubs", "bends"):
        s = (steps.get(name) or {}).get("summary")
        if s:
            print(f"{name}: {s['kept']}/{s['candidates']} kept, {s['rollbacks']} rollback(s), "
                  f"{s['refused']} refused, {s['routed_length']} mm, {times[name]} s wall")
        if (steps.get(name) or {}).get("result") and steps[name]["result"]["abort"]:
            print(f"{name}: STOPPED - {steps[name]['result']['abort']}")
    last = snaps[-1]
    for kind, n in (last.get("drc_by_kind") or {}).items():
        print(f"    {n:4d}  {kind}")
    if args.json:
        with open(args.json, "w", encoding="utf-8") as f:
            json.dump({"snapshots": snaps, "steps": steps, "seconds": times}, f, indent=1)
        print(f"Wrote {args.json}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
