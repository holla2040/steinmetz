"""Run Fusion's design rule check and say which parts the errors are near.

    steinmetz drc                    # run DRC on the active board, summarize
    steinmetz drc --near R4 C7       # only errors near these parts (globs ok)
    steinmetz drc --no-run           # just read the current (live) error list
    steinmetz drc --json C:\\tmp\\drc.json

Uses ``Board.runDrc()`` with **no rules file** (a file argument would replace
the board's design rules). The check takes 0.02-0.24 s, opens no dialog and
does not mark the document modified (measured on Fusion Insider 2707.1.23).

Fusion's DRC errors carry a position and a layer but no net or part names, so
each error is attributed to the nearest part by position: the distance from
the error to the part's nearest pad (or its origin when it has no connected
pad). ``--radius`` (default 3 mm) is how near a part must be for ``--near``.

This is the legality check for the placement loop: ``place.py`` calls
:func:`check` after it has verified a write. Exit code 0 when there are no
active errors (airwires and approved errors don't count), 1 otherwise.
"""
from __future__ import annotations

import argparse
import fnmatch
import json
import math
import sys

import boardapi
from board import Board, read_board
from bridge import FusionBridge

TYPE_NAMES = {boardapi.ERR_WARNING: "warning", boardapi.ERR_ERROR: "error",
              boardapi.ERR_AIRWIRE: "airwire"}


def part_points(board: Board) -> list[tuple[str, float, float]]:
    """``(name, x, y)`` for every part origin and every connected pad."""
    pts = [(e.name, e.x, e.y) for e in board.elements.values()]
    pts += [(board.elements[p.element_id].name, p.x, p.y)
            for p in board.pads if p.element_id in board.elements]
    return pts


def attribute(errors: list[dict], points: list[tuple[str, float, float]]) -> list[dict]:
    """Copy of ``errors`` with ``"near"`` (part name) and ``"near_mm"`` added.

    ``points`` is ``[(part name, x, y)]`` in mm. With no points both are None.
    """
    out = []
    for e in errors:
        best, best_d = None, math.inf
        for name, x, y in points:
            d = math.hypot(e["x"] - x, e["y"] - y)
            if d < best_d:
                best, best_d = name, d
        out.append({**e, "near": best,
                    "near_mm": round(best_d, 3) if best is not None else None})
    return out


def active(errors: list[dict]) -> list[dict]:
    """Errors that count against legality: not airwires, not approved."""
    return [e for e in errors
            if e["type"] != boardapi.ERR_AIRWIRE and e["state"] != boardapi.STATE_APPROVED]


def error_key(e: dict) -> tuple:
    """Identity of one error for before/after comparison.

    Type, code, layer and position to 1 um. ``signature`` is not used: it was
    not measured to be stable across runs.
    """
    return (e["type"], e["code"], e["layer"], round(e["x"], 3), round(e["y"], 3))


def new_errors(before: list[dict], after: list[dict]) -> list[dict]:
    """Active errors in ``after`` that were not in ``before`` (as a multiset)."""
    have: dict[tuple, int] = {}
    for e in active(before):
        have[error_key(e)] = have.get(error_key(e), 0) + 1
    out = []
    for e in active(after):
        k = error_key(e)
        if have.get(k, 0) > 0:
            have[k] -= 1
        else:
            out.append(e)
    return out


def near_parts(errors: list[dict], names: list[str], radius: float) -> list[dict]:
    """Attributed errors whose nearest part matches ``names`` within ``radius`` mm."""
    return [e for e in errors
            if e.get("near") is not None and e["near_mm"] <= radius
            and any(fnmatch.fnmatch(e["near"], n) for n in names)]


def summarize(errors: list[dict]) -> dict[tuple[str, str, int], int]:
    """Count by ``(type name, description, layer)``."""
    out: dict[tuple[str, str, int], int] = {}
    for e in errors:
        k = (TYPE_NAMES.get(e["type"], str(e["type"])), e["description"], e["layer"])
        out[k] = out.get(k, 0) + 1
    return out


def check(bridge: FusionBridge, board: Board | None = None,
          expect_doc: str | None = None, run: bool = True) -> dict:
    """Run DRC and return ``{"doc", "seconds", "checked", "errors", "active",
    "airwires"}``; ``errors`` are attributed to parts when ``board`` is given."""
    res = boardapi.run_drc(bridge, expect_doc, run=run)
    errs = attribute(res["errors"], part_points(board) if board else [])
    return {"doc": res["doc"], "seconds": res["seconds"], "checked": res["checked"],
            "errors": errs, "active": active(errs),
            "airwires": sum(1 for e in errs if e["type"] == boardapi.ERR_AIRWIRE)}


def format_lines(errors: list[dict], limit: int = 40) -> list[str]:
    lines = []
    for (kind, desc, layer), n in sorted(summarize(errors).items(),
                                         key=lambda kv: (-kv[1], kv[0])):
        lines.append(f"  {n:4d}  {kind:<8} {desc}  (layer {layer})")
    shown = sorted(errors, key=lambda e: (e.get("near") or "", e["description"]))
    for e in shown[:limit]:
        near = (f"near {e['near']} ({e['near_mm']:.2f} mm)"
                if e.get("near") is not None else "")
        lines.append(f"    {TYPE_NAMES.get(e['type'], e['type']):<8} {e['description']:<22} "
                     f"({e['x']:8.3f}, {e['y']:8.3f}) layer {e['layer']:<4} {near}")
    if len(shown) > limit:
        lines.append(f"    ... and {len(shown) - limit} more")
    return lines


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--near", nargs="+", default=[], metavar="REF",
                    help="only report errors whose nearest part matches (globs ok)")
    ap.add_argument("--radius", type=float, default=3.0, metavar="MM",
                    help="how near a part must be for --near (default: 3.0)")
    ap.add_argument("--no-run", action="store_true",
                    help="read the current error list without running the check")
    ap.add_argument("--doc", default=None, metavar="NAME",
                    help="refuse unless the active document's name contains NAME")
    ap.add_argument("--json", default=None, metavar="PATH",
                    help="also write the full result as JSON")
    args = ap.parse_args()

    bridge = FusionBridge().connect()
    board = read_board(bridge)
    res = check(bridge, board, expect_doc=args.doc, run=not args.no_run)
    errs = res["active"]
    if args.near:
        errs = near_parts(errs, args.near, args.radius)
    print(f"Document:  {res['doc']['name']}")
    how = "read without running" if args.no_run else f"ran in {res['seconds']:.3f} s"
    print(f"DRC:       {how}; checked={res['checked']}")
    scope = f" near {', '.join(args.near)}" if args.near else ""
    print(f"Errors:    {len(errs)} active{scope} "
          f"({len(res['active'])} on the board, {res['airwires']} airwires, "
          f"{len(res['errors']) - len(res['active']) - res['airwires']} approved)")
    for line in format_lines(errs):
        print(line)
    if args.json:
        with open(args.json, "w", encoding="utf-8") as f:
            json.dump(res, f, indent=1)
        print(f"Wrote {args.json}")
    return 1 if errs else 0


if __name__ == "__main__":
    sys.exit(main())
