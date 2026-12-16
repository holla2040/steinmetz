"""Measured layout quality of the active board: placement, routing, DRC.

    steinmetz report                     # print the numbers
    steinmetz report --json PATH         # ...and write them as JSON
    steinmetz report --label placed      # tag the snapshot (for comparisons)

A read-only snapshot (plus one ``Board.runDrc()``; ``--no-drc`` skips it) of
the numbers that say how good a layout is, taken from Fusion's own data
through the object API rather than from the placer's model:

* **Placement** - Fusion's airwire total (all nets, and without plane nets),
  the placer's MST model for the same nets, airwire crossings.
* **Routing** - connections routed out of connections needed (a net of n pads
  needs n-1), routed copper length, vias, what is left as airwires.
* **Legality** - active DRC errors by kind, each attributed to the nearest
  part; airwires and approved errors are counted separately.

``scripts/layout_pipeline.py`` runs place -> route with a report between the
steps and prints them side by side.
"""
from __future__ import annotations

import argparse
import json
import sys

import boardapi
import drc as drc_mod
from board import Board, read_board
from bridge import FusionBridge
from place import Placer


def snapshot(bridge: FusionBridge, label: str = "", expect_doc: str | None = None,
             run_drc: bool = True, ignore_nets: list[str] | None = None) -> dict:
    """Collect the report numbers for the active board. See the module docstring."""
    live = boardapi.read_live(bridge, expect_doc)
    board = read_board(bridge)
    return build(board, live,
                 drc_mod.check(bridge, board, expect_doc) if run_drc else None,
                 label, ignore_nets)


def build(board: Board, live: dict, check: dict | None, label: str = "",
          ignore_nets: list[str] | None = None) -> dict:
    """Pure part of :func:`snapshot` (no Fusion calls)."""
    poured = boardapi.poured_nets(live)
    placer = Placer(board, ignore_nets or [], 0.1, 1.0, grid_mode="none",
                    poured=poured, hidden=boardapi.hidden_nets(live))
    plane = {board.signals[sid] for sid in placer.ignore if sid in board.signals}
    total, unrouted = boardapi.connection_counts(live)
    sig_total = sum(max(0, s["contacts"] - 1) for n, s in live["signals"].items()
                    if n not in plane)
    sig_unrouted = sum(1 for a in live["airwires"] if a["signal"] not in plane)
    out = {
        "label": label, "doc": live["doc"]["name"], "modified": live["doc"]["modified"],
        "parts": len(live["elements"]), "nets": len(live["signals"]),
        "plane_nets": sorted(plane), "poured_nets": sorted(poured),
        "airwires": len(live["airwires"]),
        "airwire_mm": round(boardapi.airwire_total(live), 3),
        "signal_airwires": sig_unrouted,
        "signal_airwire_mm": round(boardapi.airwire_total(live, plane), 3),
        "model_mst_mm": round(placer.airwire(placer.orig), 3),
        "model_crossings": placer.crossings(placer.orig),
        "connections": total, "connections_routed": total - unrouted,
        "signal_connections": sig_total,
        "signal_connections_routed": sig_total - sig_unrouted,
        "routed_mm": round(sum(s["routed_length"] for s in live["signals"].values()), 3),
        "wires": sum(s["wires"] for s in live["signals"].values()),
        "vias": sum(s["vias"] for s in live["signals"].values()),
    }
    out["completion_pct"] = round(100.0 * out["connections_routed"] / total, 1) if total else 100.0
    out["signal_completion_pct"] = (round(100.0 * out["signal_connections_routed"] / sig_total, 1)
                                    if sig_total else 100.0)
    if check is not None:
        act = check["active"]
        out["drc_seconds"] = check["seconds"]
        out["drc_errors"] = len(act)
        out["drc_by_kind"] = {f"{k[0]}: {k[1]} (layer {k[2]})": n
                              for k, n in sorted(drc_mod.summarize(act).items())}
        by_part: dict[str, int] = {}
        for e in act:
            if e.get("near") is not None:
                by_part[e["near"]] = by_part.get(e["near"], 0) + 1
        out["drc_by_part"] = dict(sorted(by_part.items(), key=lambda kv: -kv[1]))
    return out


ROWS = [("parts", "Parts"), ("nets", "Nets"),
        ("airwires", "Airwires (all nets)"), ("airwire_mm", "Airwire length, all nets (mm)"),
        ("signal_airwires", "Airwires, signal nets"),
        ("signal_airwire_mm", "Airwire length, signal nets (mm)"),
        ("model_mst_mm", "Placer MST model, signal nets (mm)"),
        ("model_crossings", "Airwire crossings (model)"),
        ("connections_routed", "Connections routed"), ("connections", "Connections needed"),
        ("completion_pct", "Routing completion, all nets (%)"),
        ("signal_completion_pct", "Routing completion, signal nets (%)"),
        ("routed_mm", "Routed copper (mm)"), ("wires", "Wires"), ("vias", "Vias"),
        ("drc_errors", "Active DRC errors")]


def table(snaps: list[dict]) -> list[str]:
    """Side-by-side text table of one or more snapshots."""
    width = max(len(t) for _, t in ROWS) + 2
    cols = [max(12, len(s.get("label") or "") + 2) for s in snaps]
    lines = [" " * width + "".join(f"{(s.get('label') or ''):>{c}}" for s, c in zip(snaps, cols))]
    for key, title in ROWS:
        if not any(key in s for s in snaps):
            continue
        lines.append(f"{title:<{width}}"
                     + "".join(f"{s.get(key, '-'):>{c}}" for s, c in zip(snaps, cols)))
    return lines


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--label", default="")
    ap.add_argument("--no-drc", action="store_true", help="skip the DRC run")
    ap.add_argument("--ignore-nets", nargs="+", default=[], metavar="PAT",
                    help="extra net-name patterns to treat as plane nets")
    ap.add_argument("--doc", default=None, metavar="NAME",
                    help="refuse unless the active document's name contains NAME")
    ap.add_argument("--json", default=None, metavar="PATH")
    args = ap.parse_args()
    bridge = FusionBridge().connect()
    snap = snapshot(bridge, args.label, args.doc, not args.no_drc, args.ignore_nets)
    print(f"Document: {snap['doc']}" + ("  (unsaved changes)" if snap["modified"] else ""))
    print(f"Plane nets left out of the signal numbers: "
          f"{', '.join(snap['plane_nets']) or 'none'}")
    for line in table([snap])[1:]:
        print(line)
    for kind, n in (snap.get("drc_by_kind") or {}).items():
        print(f"    {n:4d}  {kind}")
    if snap.get("drc_by_part"):
        print("    nearest parts: " + ", ".join(f"{p} x{n}" for p, n in
                                                list(snap["drc_by_part"].items())[:12]))
    if args.json:
        with open(args.json, "w", encoding="utf-8") as f:
            json.dump(snap, f, indent=1)
        print(f"Wrote {args.json}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
