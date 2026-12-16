"""Route short, same-layer airwires after placement, checked by Fusion's DRC.

    steinmetz route                      # straight stubs up to 5 mm, DRC-checked
    steinmetz route --max-length 12 --bends
    steinmetz route --only R4 C7         # only airwires touching these parts
    steinmetz route --nets "SPI_*"       # only these nets
    steinmetz route --dry-run            # show the plan, write nothing
    steinmetz route --paths plan.json    # draw given paths (with vias), same check
    steinmetz route --ripup OUT LED_A    # unroute whole nets again

What it is: a *draw-and-check* loop, not a router. Fusion's routing calls
(``SignalRouting.routeAirWires``) draw a path between an airwire's two ends
and avoid nothing - a straight route goes through other parts' pads without
complaint (measured on Fusion Insider 2707.1.23). So each candidate is drawn,
``Board.runDrc()`` is run, and the route is kept only if DRC reports nothing
new. Otherwise it is taken out again and the next bend style is tried.

Per airwire, inside one ``execute`` call:

1. draw it with ``routeAirWires([airwire], layer, width, bendStyle)``;
2. ``runDrc()``; compare the active errors with the list before the route;
3. no new error -> keep. Any new error or warning -> roll back with one
   point ``RIPUP (x y);`` per new wire (midpoint first, then other points on
   the wire until ``Wire.isValid`` says it is gone) and try the next style.

Why ``RIPUP``: ``Wire.deleteMe()`` is refused on a board linked to a schematic,
and ``UNDO;`` is unusable here because ``runDrc()`` is itself an undo step. A
point ``RIPUP`` removes exactly the wire under that point. After every rollback
the routed length of *every* signal is compared with its value before the
attempt; if anything else changed the run stops and says so.

Other measured facts handled here:

* Airwire objects go stale after any route; each one is looked up again by its
  end points just before use, so a call is never repeated on the same airwire
  (repeating ``routeContacts`` / ``routePath`` stacks duplicate wires).
* ``RIPUP`` un-fills pours; they are refilled with ``PolyPour.fillVisible``.
* Width 0 means the net class width, and fails if that is 0 too (``--width``).
* Only airwires whose two ends connect on one outer layer are candidates; nets
  with a pour or with hidden airwires are skipped unless asked for.

**Given paths** (``--paths``, :func:`plan_paths`): when the planner - an agent
or a person - supplies the geometry, each path (points and layer changes) is
drawn with ``SignalRouting.route(RouteInput)`` and goes through the same DRC
check and rollback (vias are removed with ``Via.deleteMe()``). The result says,
per path, kept or which DRC errors at which positions it caused, which is what
a planner needs to revise the path.

Writes are unsaved. Nothing here saves the document.
"""
from __future__ import annotations

import argparse
import fnmatch
import json
import sys
import time

import boardapi
import drc as drc_mod
from bridge import FusionBridge

STRAIGHT, H_THEN_V, V_THEN_H, STRAIGHT_THEN_DIAG, DIAG_THEN_STRAIGHT = 0, 1, 2, 3, 4
STYLE_NAMES = {STRAIGHT: "straight", H_THEN_V: "horizontal-then-vertical",
               V_THEN_H: "vertical-then-horizontal",
               STRAIGHT_THEN_DIAG: "straight-then-diagonal",
               DIAG_THEN_STRAIGHT: "diagonal-then-straight"}
BEND_STYLES = [STRAIGHT, STRAIGHT_THEN_DIAG, DIAG_THEN_STRAIGHT, H_THEN_V, V_THEN_H]
PATH = -1                      # "style" of an explicit path (plan_paths)
STYLE_NAMES[PATH] = "given path"


def _part(contact: str | None) -> str | None:
    """``C1.1`` -> ``C1`` (the contact name's part)."""
    return contact.rsplit(".", 1)[0] if contact else None


def plan_stubs(live: dict, max_length: float = 5.0,
               only_parts: list[str] | None = None,
               nets: list[str] | None = None,
               skip_nets: set[str] | frozenset[str] = frozenset(),
               layer: str = "auto", styles: list[int] | None = None) -> list[dict]:
    """Choose the airwires to try, shortest first. Pure; no Fusion calls.

    ``live`` is :func:`boardapi.read_live`. An airwire is a candidate when its
    length is in ``(0, max_length]``, both ends connect on one outer copper
    layer, its net is not in ``skip_nets``, and - if given - its net matches
    ``nets`` and one of its end parts matches ``only_parts`` (globs).
    ``layer`` is ``auto`` (top if possible, else bottom), ``top`` or ``bottom``.
    Returns ``[{"signal", "x1", "y1", "x2", "y2", "start", "end", "length",
    "layer", "styles"}]``.
    """
    top, bottom = live["copper"]["top"], live["copper"]["bottom"]
    styles = list(styles) if styles else [STRAIGHT]
    out = []
    for a in live["airwires"]:
        if not (0.0 < a["length"] <= max_length) or a["signal"] in skip_nets:
            continue
        if nets and not any(fnmatch.fnmatch(a["signal"], p) for p in nets):
            continue
        if only_parts:
            ends = [_part(a["start"]), _part(a["end"])]
            if not any(e and fnmatch.fnmatch(e, p) for e in ends for p in only_parts):
                continue
        if layer == "top":
            use = top if top in a["layers"] else None
        elif layer == "bottom":
            use = bottom if bottom in a["layers"] else None
        else:
            use = top if top in a["layers"] else (bottom if bottom in a["layers"] else None)
        if use is None:
            continue
        out.append({"signal": a["signal"], "x1": a["x1"], "y1": a["y1"],
                    "x2": a["x2"], "y2": a["y2"], "start": a["start"], "end": a["end"],
                    "length": a["length"], "layer": use, "styles": styles})
    out.sort(key=lambda c: (c["length"], c["signal"], c["x1"], c["y1"]))
    return out


_ROUTE_SCRIPT = '''
import collections, time
def _keys(b):
    c = collections.Counter()
    for e in _items(b.errors):
        if e.errorType != 4 and e.state != 2:
            c[(e.errorType, e.code, e.layer, round(_mm(e.x), 3), round(_mm(e.y), 3),
               e.description)] += 1
    return c
def _lengths(b):
    return dict((s.name, (s.totalLength, s.vias.count)) for s in _items(b.signals))
def _layer(v, cu):
    if v in (None, 'top'): return cu['top']
    if v == 'bottom': return cu['bottom']
    return int(v)
def _draw_path(s, c, cu, width):
    steps = c['steps']
    ri = s.routing.createInput(_pt(steps[0][0], steps[0][1]), _layer(c.get('layer'), cu),
                               _iu(c.get('width') or 0) or width)
    for st in steps[1:]:
        if isinstance(st, dict):
            ri.changeLayer(_layer(st['layer'], cu), _iu(st.get('drill') or 0),
                           _iu(st.get('diameter') or 0))
        else:
            ri.lineTo(_pt(st[0], st[1]))
    return s.routing.route(ri)
def _rip_points(w):
    """Where to click a wire with RIPUP, best first: the midpoint, the quarter
    points, then the ends (internal units). Ends come last because an end on a
    pad may also be the end of a route that was kept; the length check after
    the rollback catches that if it happens."""
    sx, sy, ex, ey = w.startPoint.x, w.startPoint.y, w.endPoint.x, w.endPoint.y
    at = lambda f: (sx + (ex - sx) * f, sy + (ey - sy) * f)
    return [at(0.5), at(0.25), at(0.75), (ex, ey), (sx, sy)]
def _rip_wires(b, wires):
    """Remove each wire with point RIPUPs until Wire.isValid says it is gone.

    A point RIPUP takes the object under the point, and over a pad that is the
    pad: it reports status 0 and removes nothing. Measured 2026-12-02: a bend
    route drew a 0.2 mm jog whose midpoint lay on C1's pad, so a midpoint-only
    rollback left it on the board. Midpoints go first, for every wire (a shared
    bend corner is only free once the other wire is gone), then the remaining
    wires are tried at their other points."""
    res, todo = [], [(w, _rip_points(w)) for w in wires]
    for rnd in range(5):
        left = []
        for w, pts in todo:
            if not w.isValid:
                continue
            if rnd >= len(pts):
                left.append((w, pts)); continue
            x, y = pts[rnd]
            res += _commands(b, ['RIPUP (%.5fmm %.5fmm);' % (_mm(x), _mm(y))])
            if w.isValid:
                left.append((w, pts))
        todo = left
        if not todo:
            break
    for w, _ in todo:
        res.append({'command': 'RIPUP (wire)', 'status': 2,
                    'messages': ['wire still present after RIPUP at every point tried']})
    return res
def _find(s, c):
    tol = 4          # internal units, about 0.01 um
    p, q = (_iu(c['x1']), _iu(c['y1'])), (_iu(c['x2']), _iu(c['y2']))
    near = lambda a, pt: abs(a.x - pt[0]) <= tol and abs(a.y - pt[1]) <= tol
    for a in _items(s.airWires):
        if (near(a.startPoint, p) and near(a.endPoint, q)) or \\
           (near(a.startPoint, q) and near(a.endPoint, p)):
            return a
    return None
def run(_context):
    b = _board()
    cu = _copper(b)
    plan, width = __PLAN__, _iu(__WIDTH__)
    t0 = time.time()
    pours = [(p, bool(p.fillVisible)) for s in _items(b.signals) for p in _items(s.polyPours)]
    airwires_before = b.airWires.count
    if b.runDrc() is None:
        raise RuntimeError('Board.runDrc() returned null (the check did not run)')
    base = _keys(b)
    errors_before = sum(base.values())
    results, ripped, abort, drc_runs = [], False, None, 1
    for k, c in enumerate(plan):
        s = b.signals.itemByName(c['signal'])
        entry = dict(c); entry['kept'] = False; entry['attempts'] = []
        results.append(entry)
        if s is None:
            entry['skipped'] = 'no such signal'; continue
        is_path = 'steps' in c
        for style in c['styles']:
            aw = None if is_path else _find(s, c)
            if aw is None and not is_path:
                entry['skipped'] = 'airwire no longer present'; break
            before = _lengths(b)
            try:
                if is_path:
                    r = _draw_path(s, c, cu, width)
                else:
                    r = s.routing.routeAirWires([aw], c['layer'], width, style)
            except Exception as ex:
                entry['attempts'].append({'style': style, 'error': str(ex)})
                continue
            wires = _items(r.wires); vias = _items(r.vias)
            routed = sum(_mm(w.length) for w in wires)
            b.runDrc(); drc_runs += 1
            now = _keys(b)
            new = now - base
            if not new:
                entry['kept'] = True; entry['style'] = style
                entry['routed_length'] = round(routed, 4); entry['wires'] = len(wires)
                entry['vias'] = len(vias)
                entry['width'] = _mm(wires[0].width) if wires else None
                base = now
                break
            # vias first: a deleted via leaves an airwire, then each wire is ripped
            # up at its midpoint. If a via refuses (airwires out of date), rip the
            # wires and try the vias again.
            left = []
            for v in vias:
                try:
                    v.deleteMe()
                except Exception:
                    left.append(v)
            res = _rip_wires(b, wires)
            for v in left:
                try:
                    if v.isValid:
                        v.deleteMe()
                except Exception as ex:
                    res.append({'command': 'Via.deleteMe', 'status': 2, 'messages': [str(ex)]})
            ripped = True
            ok = _lengths(b) == before
            entry['attempts'].append({
                'style': style, 'rolled_back': ok,
                'new_errors': [{'type': e[0], 'code': e[1], 'layer': e[2], 'x': e[3],
                                'y': e[4], 'description': e[5], 'count': n}
                               for e, n in sorted(new.items())]})
            if not ok:
                abort = ('rollback of %s (%s-%s) did not restore the routed lengths and '
                         'via counts; RIPUP results %r'
                         % (c['signal'], c['start'], c['end'], res))
                break
        if abort:
            break
        if k % 10 == 9:
            adsk.doEvents()
    refilled = 0
    if ripped:
        for p, was in pours:
            if was and not p.fillVisible:
                p.fillVisible = True; refilled += 1
    b.runDrc(); drc_runs += 1
    final = _keys(b)
    _emit({'doc': _doc(), 'results': results, 'abort': abort,
           'airwires_before': airwires_before, 'airwires_after': b.airWires.count,
           'errors_before': errors_before, 'errors_after': sum(final.values()),
           'drc_runs': drc_runs, 'pours_refilled': refilled,
           'seconds': round(time.time() - t0, 3)})
'''


def route_stubs(bridge: FusionBridge, plan: list[dict], width: float = 0.0,
                expect_doc: str | None = None) -> dict:
    """Draw each planned airwire, DRC-check it, roll back the ones that fail.

    Returns ``{"doc", "results", "abort", "airwires_before", "airwires_after",
    "errors_before", "errors_after", "drc_runs", "pours_refilled", "seconds"}``.
    ``plan`` entries come from :func:`plan_stubs` (airwires) or
    :func:`plan_paths` (explicit paths, possibly with vias); both kinds are
    drawn, checked and rolled back the same way.
    Each result is the plan entry plus ``kept`` and either ``style``,
    ``routed_length``, ``wires``, ``vias``, ``width`` (kept) or ``attempts`` - one per
    style tried, with the new DRC errors that caused the rollback, or the
    error text when Fusion refused the route - or ``skipped``.
    ``abort`` is None unless a rollback could not be confirmed.
    """
    script = (_ROUTE_SCRIPT.replace("__PLAN__", repr(plan))
              .replace("__WIDTH__", repr(float(width))))
    return bridge.run_json(boardapi._HELPERS + script, expect_doc)


def plan_paths(paths: list[dict], live: dict) -> list[dict]:
    """Validate explicit route paths and turn them into plan entries.

    This is the call for an agent (or a person) that has planned the geometry:
    Fusion's routing API draws whatever path it is given, so the planner
    supplies the path and DRC is the check. Each path::

        {"signal": "OUT", "layer": "top", "width": 0,
         "steps": [[23.075, 11.365], [21.3, 11.365],
                   {"layer": "bottom", "drill": 0.4},
                   [22.6, 8.6], {"layer": "top"}, [30.65, 14.0]]}

    ``steps`` starts with a point (mm); each further step is a point (a
    straight wire to it on the current layer) or a layer change (a via at the
    current point). ``layer`` is ``top``, ``bottom`` or a layer number;
    ``width`` 0 means the net class width; ``drill`` 0 the class drill;
    ``diameter`` 0 the design rules' annular ring. Raises ``ValueError``
    naming the first bad path. Pure; no Fusion calls.
    """
    out = []
    for k, p in enumerate(paths):
        where = f"path {k} ({p.get('signal')!r})"
        if p.get("signal") not in live["signals"]:
            raise ValueError(f"{where}: no such signal on the board")
        steps = p.get("steps") or []
        is_pt = lambda s: (isinstance(s, (list, tuple)) and len(s) == 2
                           and all(isinstance(v, (int, float)) for v in s))
        if len(steps) < 2 or not is_pt(steps[0]):
            raise ValueError(f"{where}: steps must start with a point and have a second step")
        pts, clean = [], []
        for s in steps:
            if is_pt(s):
                if pts and tuple(s) == pts[-1] and not isinstance(clean[-1], dict):
                    raise ValueError(f"{where}: two consecutive points are equal")
                pts.append((float(s[0]), float(s[1])))
                clean.append([float(s[0]), float(s[1])])
            elif isinstance(s, dict) and "layer" in s:
                clean.append({"layer": s["layer"], "drill": float(s.get("drill") or 0),
                              "diameter": float(s.get("diameter") or 0)})
            else:
                raise ValueError(f"{where}: a step must be [x, y] or {{'layer': ...}}")
        if isinstance(clean[-1], dict):
            raise ValueError(f"{where}: the path ends on a layer change")
        if len(pts) < 2:
            raise ValueError(f"{where}: needs at least two points")
        length = sum(((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2) ** 0.5
                     for a, b in zip(pts, pts[1:]))
        out.append({"signal": p["signal"], "layer": p.get("layer", "top"),
                    "width": float(p.get("width") or 0), "steps": clean,
                    "x1": pts[0][0], "y1": pts[0][1], "x2": pts[-1][0], "y2": pts[-1][1],
                    "start": f"({pts[0][0]:g},{pts[0][1]:g})",
                    "end": f"({pts[-1][0]:g},{pts[-1][1]:g})",
                    "length": round(length, 4), "styles": [PATH]})
    return out


def _akey(c: dict) -> tuple:
    """Identity of an airwire: its signal and its two end points (to 1 um)."""
    ends = sorted([(round(c["x1"], 3), round(c["y1"], 3)),
                   (round(c["x2"], 3), round(c["y2"], 3))])
    return (c["signal"], ends[0], ends[1])


def route_rounds(bridge: FusionBridge, plan_fn, width: float = 0.0,
                 expect_doc: str | None = None, max_rounds: int = 8) -> dict:
    """Plan, route, re-read and plan again until a round adds nothing.

    Routing one connection of a net changes that net's remaining airwires
    (Fusion recomputes them, and their ends can move onto the new wire), so a
    plan made once goes stale. Each round calls ``plan_fn(live)`` on a fresh
    :func:`boardapi.read_live`, leaves out airwires that already failed, and
    runs :func:`route_stubs`. Stops when the plan is empty, when a round keeps
    nothing, on an abort, or after ``max_rounds``.

    Returns one merged :func:`route_stubs` result (each entry gains ``round``)
    plus ``rounds``; ``results`` is empty when there was nothing to try.
    """
    tried: set[tuple] = set()
    merged: dict | None = None
    live = None
    for rnd in range(1, max_rounds + 1):
        live = boardapi.read_live(bridge, expect_doc)
        plan = [c for c in plan_fn(live) if _akey(c) not in tried]
        if not plan:
            break
        res = route_stubs(bridge, plan, width, expect_doc)
        for r in res["results"]:
            r["round"] = rnd
            if not r.get("skipped"):
                tried.add(_akey(r))
        if merged is None:
            merged = dict(res, rounds=1)
        else:
            merged["results"] += res["results"]
            merged["rounds"] = rnd
            for k in ("drc_runs", "pours_refilled"):
                merged[k] += res[k]
            merged["seconds"] = round(merged["seconds"] + res["seconds"], 3)
            for k in ("airwires_after", "errors_after", "abort", "doc"):
                merged[k] = res[k]
        if res["abort"] or not any(r["kept"] for r in res["results"]):
            break
    if merged is None:
        n = len(live["airwires"]) if live else 0
        merged = {"doc": live["doc"] if live else None, "results": [], "abort": None,
                  "airwires_before": n, "airwires_after": n, "errors_before": None,
                  "errors_after": None, "drc_runs": 0, "pours_refilled": 0,
                  "seconds": 0.0, "rounds": 0}
    return merged


def ripup(bridge: FusionBridge, signals: list[str],
          expect_doc: str | None = None) -> dict:
    """Unroute whole signals with ``RIPUP <names>;`` and refill the pours.

    Removes **all** routed copper of the named signals, not only what
    :func:`route_stubs` drew. Names must be given: a bare ``RIPUP;`` is never
    sent. Returns the per-signal routed length before and after.
    """
    for n in signals:
        if not n or any(ch in n for ch in " ;'\"()"):
            raise ValueError(f"not a plain signal name: {n!r}")
    body = "\n".join([
        "def run(_context):",
        "    b = _board()",
        f"    names = {list(signals)!r}",
        "    have = dict((s.name, s) for s in _items(b.signals))",
        "    missing = [n for n in names if n not in have]",
        "    if missing:",
        "        raise RuntimeError('no such signal(s): %s' % ', '.join(missing))",
        "    pours = [(p, bool(p.fillVisible)) for s in _items(b.signals)",
        "             for p in _items(s.polyPours)]",
        "    before = dict((n, _mm(have[n].totalLength)) for n in names)",
        "    res = _commands(b, ['RIPUP ' + ' '.join(names) + ';'])",
        "    for p, was in pours:",
        "        if was and not p.fillVisible:",
        "            p.fillVisible = True",
        "    after = dict((n, _mm(have[n].totalLength)) for n in names)",
        "    _emit({'doc': _doc(), 'command': res, 'before': before, 'after': after,",
        "           'airwires': b.airWires.count})",
    ])
    return bridge.run_json(body, expect_doc)


def summarize(res: dict) -> dict:
    """Totals for a :func:`route_stubs` result."""
    results = res["results"]
    kept = [r for r in results if r["kept"]]
    skipped = [r for r in results if r.get("skipped")]
    failed = [r for r in results if not r["kept"] and not r.get("skipped")]
    return {"candidates": len(results), "kept": len(kept), "failed": len(failed),
            "skipped": len(skipped),
            "routed_length": round(sum(r["routed_length"] for r in kept), 3),
            "attempts": sum(len(r["attempts"]) for r in results) + len(kept),
            "rollbacks": sum(1 for r in results for a in r["attempts"]
                             if "new_errors" in a),
            "refused": sum(1 for r in results for a in r["attempts"] if "error" in a),
            "airwires_before": res["airwires_before"],
            "airwires_after": res["airwires_after"],
            "errors_before": res["errors_before"], "errors_after": res["errors_after"]}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--max-length", type=float, default=5.0, metavar="MM",
                    help="longest airwire to try (default: 5.0)")
    ap.add_argument("--only", nargs="+", default=[], metavar="REF",
                    help="only airwires that end on these parts (globs ok)")
    ap.add_argument("--nets", nargs="+", default=[], metavar="PAT",
                    help="only these nets (globs ok)")
    ap.add_argument("--layer", choices=["auto", "top", "bottom"], default="auto")
    ap.add_argument("--bends", action="store_true",
                    help="after a straight route fails DRC, try the four bend styles")
    ap.add_argument("--width", type=float, default=0.0, metavar="MM",
                    help="wire width; 0 (default) uses each net's class width")
    ap.add_argument("--include-poured", action="store_true",
                    help="also route nets that have a pour (skipped by default)")
    ap.add_argument("--dry-run", action="store_true", help="print the plan and stop")
    ap.add_argument("--paths", default=None, metavar="FILE",
                    help="instead of airwires: draw the explicit paths in this JSON "
                         "file (a list, or {\"paths\": [...]}; see plan_paths), "
                         "DRC-check each and roll back the ones that fail")
    ap.add_argument("--ripup", nargs="+", default=[], metavar="NET",
                    help="instead of routing: unroute these nets completely")
    ap.add_argument("--doc", default=None, metavar="NAME",
                    help="refuse unless the active document's name contains NAME")
    ap.add_argument("--json", default=None, metavar="PATH")
    args = ap.parse_args()

    bridge = FusionBridge(timeout=300).connect()
    if args.ripup:
        r = ripup(bridge, args.ripup, expect_doc=args.doc)
        print(f"Document: {r['doc']['name']}")
        for n in args.ripup:
            print(f"  {n:<16} routed {r['before'][n]:.3f} mm -> {r['after'][n]:.3f} mm")
        print(f"Airwires now: {r['airwires']}. Changes are unsaved.")
        return 0

    started = time.monotonic()
    live = boardapi.read_live(bridge, expect_doc=args.doc)
    skip = set(boardapi.hidden_nets(live))
    if not args.include_poured:
        skip |= boardapi.poured_nets(live)
    styles = BEND_STYLES if args.bends else [STRAIGHT]

    def planner(snapshot: dict) -> list[dict]:
        return plan_stubs(snapshot, args.max_length, args.only, args.nets, skip,
                          args.layer, styles)

    plan = planner(live)
    if args.paths:
        with open(args.paths, encoding="utf-8") as f:
            given = json.load(f)
        try:
            plan = plan_paths(given["paths"] if isinstance(given, dict) else given, live)
        except ValueError as exc:
            ap.error(str(exc))
    print(f"Document:   {live['doc']['name']}")
    print(f"Airwires:   {len(live['airwires'])} "
          f"({boardapi.airwire_total(live):.1f} mm); "
          + (f"{len(plan)} given path(s)" if args.paths else
             f"{len(plan)} candidate(s) <= {args.max_length:g} mm"
             + (f"; skipping nets {', '.join(sorted(skip))}" if skip else "")))
    if args.dry_run or not plan:
        for c in plan:
            print(f"  {c['signal']:<12} {c['start'] or '(copper)':<8} -> "
                  f"{c['end'] or '(copper)':<8} {c['length']:7.3f} mm  layer {c['layer']}")
        print("Dry run: nothing written." if args.dry_run else "Nothing to route.")
        return 0

    if args.paths:
        res = dict(route_stubs(bridge, plan, args.width, expect_doc=args.doc), rounds=1)
    else:
        res = route_rounds(bridge, planner, args.width, expect_doc=args.doc)
    for r in res["results"]:
        ends = f"{r['start'] or '(copper)'} -> {r['end'] or '(copper)'}"
        if r["kept"]:
            print(f"  kept     {r['signal']:<12} {ends:<20} {r['routed_length']:7.3f} mm  "
                  f"{STYLE_NAMES[r['style']]}, layer {r['layer']}"
                  + (f", {r['vias']} via(s)" if r.get("vias") else ""))
        elif r.get("skipped"):
            print(f"  skipped  {r['signal']:<12} {ends:<20} {r['skipped']}")
        else:
            why = []
            for a in r["attempts"]:
                if "error" in a:
                    why.append(f"{STYLE_NAMES[a['style']]}: refused ({a['error']})")
                else:
                    kinds = sorted({e["description"] for e in a["new_errors"]})
                    n = sum(e["count"] for e in a["new_errors"])
                    why.append(f"{STYLE_NAMES[a['style']]}: {n} new DRC "
                               f"({', '.join(kinds)})")
            print(f"  removed  {r['signal']:<12} {ends:<20} {'; '.join(why)}")
    s = summarize(res)
    print(f"\nRouted {s['kept']} of {s['candidates']} candidate(s), "
          f"{s['routed_length']:.1f} mm of copper; {s['failed']} rolled back, "
          f"{s['skipped']} skipped. {res['rounds']} round(s), {res['drc_runs']} DRC runs, "
          f"{res['seconds']:.2f} s in Fusion.")
    print(f"Airwires:   {s['airwires_before']} -> {s['airwires_after']}")
    print(f"DRC errors: {s['errors_before']} -> {s['errors_after']} (active, not airwires)")

    # Verify out-of-band: re-read and re-check instead of trusting the script.
    after = boardapi.read_live(bridge, expect_doc=args.doc)
    check = drc_mod.check(bridge, expect_doc=args.doc)
    ok = True
    if len(after["airwires"]) != s["airwires_after"]:
        ok = False
        print(f"WARNING: re-read shows {len(after['airwires'])} airwires, "
              f"the routing script reported {s['airwires_after']}.")
    if len(check["active"]) > s["errors_before"]:
        ok = False
        print(f"WARNING: the board now has {len(check['active'])} active DRC errors, "
              f"{s['errors_before']} before routing. Inspect before saving.")
    if res["abort"]:
        ok = False
        print(f"STOPPED: {res['abort']}")
    if ok:
        print("Verified by re-reading: airwire count matches and DRC is no worse "
              "than before.")
    if args.json:
        with open(args.json, "w", encoding="utf-8") as f:
            json.dump({"first_plan": plan, "result": res, "summary": s}, f, indent=1)
    print(f"Elapsed: {time.monotonic() - started:.1f}s. Changes are unsaved - "
          "save in Fusion to keep them.")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
