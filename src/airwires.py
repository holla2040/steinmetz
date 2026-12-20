"""Fusion's own airwires next to the placer's MST model (read-only).

    steinmetz airwires               # per-net table, totals, verdict
    steinmetz airwires --all         # include nets that agree
    steinmetz airwires --json PATH

The placer scores a placement with a Euclidean minimum spanning tree over each
net's pads (``place.mst_len``). Fusion draws its own ratsnest, readable as
``Board.airWires``. A newly imported board may need RATSNEST to initialize
and DRC to refresh totals after moves. This compares both values per net.

* On an **unrouted** net a mismatch warrants checking pad positions and
  whether Fusion has refreshed the ratsnest. Imported boards can show
  discrepancies even after the placement pad-position check passes.
* On a **partly routed** net, or one connected through a pour, Fusion's
  airwires are shorter than the MST: the MST treats every net as unrouted.
  Those nets are listed as ``routed`` and left out of the verdict.

Exit code 0 when every unrouted net agrees within ``--tolerance`` mm, else 1.
"""
from __future__ import annotations

import argparse
import json
import sys

import boardapi
from board import Board, read_board
from bridge import FusionBridge
from place import mst_len


def compare(board: Board, live: dict, tolerance: float = 0.01) -> dict:
    """Per-net MST length vs the sum of Fusion's airwire lengths.

    Returns ``{"nets": [{"net", "pads", "mst", "fusion", "airwires", "diff",
    "status"}], "mst_total", "fusion_total", "unrouted_mst", "unrouted_fusion",
    "mismatched": [names]}``. ``status`` is ``ok`` / ``mismatch`` for nets with
    no copper and no pour, ``routed`` otherwise.
    """
    fusion: dict[str, float] = {}
    count: dict[str, int] = {}
    for a in live["airwires"]:
        fusion[a["signal"]] = fusion.get(a["signal"], 0.0) + a["length"]
        count[a["signal"]] = count.get(a["signal"], 0) + 1
    rows = []
    for sid, pads in board.net_pads().items():
        name = board.signals.get(sid, "")
        sig = live["signals"].get(name, {})
        mst = mst_len([(p.x, p.y) for p in pads])
        fus = fusion.get(name, 0.0)
        routed = bool(sig.get("wires") or sig.get("vias") or sig.get("pour_layers"))
        diff = fus - mst
        status = "routed" if routed else ("ok" if abs(diff) <= tolerance else "mismatch")
        rows.append({"net": name, "pads": len(pads), "mst": round(mst, 4),
                     "fusion": round(fus, 4), "airwires": count.get(name, 0),
                     "diff": round(diff, 4), "status": status})
    rows.sort(key=lambda r: (r["status"] == "ok", -abs(r["diff"]), r["net"]))
    unrouted = [r for r in rows if r["status"] != "routed"]
    return {"nets": rows,
            "mst_total": round(sum(r["mst"] for r in rows), 4),
            "fusion_total": round(sum(r["fusion"] for r in rows), 4),
            "unrouted_mst": round(sum(r["mst"] for r in unrouted), 4),
            "unrouted_fusion": round(sum(r["fusion"] for r in unrouted), 4),
            "mismatched": [r["net"] for r in rows if r["status"] == "mismatch"]}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--tolerance", type=float, default=0.01, metavar="MM",
                    help="allowed per-net difference on unrouted nets (default: 0.01)")
    ap.add_argument("--all", action="store_true", help="list nets that agree too")
    ap.add_argument("--doc", default=None, metavar="NAME",
                    help="refuse unless the active document's name contains NAME")
    ap.add_argument("--json", default=None, metavar="PATH")
    args = ap.parse_args()

    bridge = FusionBridge().connect()
    live = boardapi.read_live(bridge, expect_doc=args.doc)
    board = read_board(bridge)
    res = compare(board, live, args.tolerance)
    print(f"Document: {live['doc']['name']}")
    print(f"{'net':<16}{'pads':>5}{'MST mm':>11}{'Fusion mm':>11}{'airwires':>9}"
          f"{'diff':>10}  status")
    for r in res["nets"]:
        if r["status"] == "ok" and not args.all:
            continue
        print(f"{r['net']:<16}{r['pads']:>5}{r['mst']:>11.3f}{r['fusion']:>11.3f}"
              f"{r['airwires']:>9}{r['diff']:>10.3f}  {r['status']}")
    n_ok = sum(1 for r in res["nets"] if r["status"] == "ok")
    n_routed = sum(1 for r in res["nets"] if r["status"] == "routed")
    print(f"\nAll nets:      MST {res['mst_total']:.3f} mm, Fusion {res['fusion_total']:.3f} mm")
    print(f"Unrouted nets: MST {res['unrouted_mst']:.3f} mm, Fusion "
          f"{res['unrouted_fusion']:.3f} mm  ({n_ok} agree, "
          f"{len(res['mismatched'])} differ, {n_routed} routed/poured left out)")
    if args.json:
        with open(args.json, "w", encoding="utf-8") as f:
            json.dump(res, f, indent=1)
    if res["mismatched"]:
        print(f"MISMATCH on unrouted nets: {', '.join(res['mismatched'])}")
        return 1
    print("MST model agrees with Fusion's airwires on every unrouted net.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
