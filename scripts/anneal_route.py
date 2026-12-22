"""Route the best layout of every placement trial and add the routing to the replay page.

    python scripts/anneal_route.py --simulate        # six new trials of the 70 x 60 mm Atlas-48
    python scripts/anneal_route.py --route           # route all 11 boards (g++, on Windows through Ubuntu WSL)
    python scripts/anneal_route.py --serve           # build output/annealing-routed/index.html and serve it

Boards 1 to 10 reuse the trials saved by anneal_boards.py. Nothing here talks to Fusion.
"""
from __future__ import annotations

import argparse
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
import json
import math
from pathlib import Path
import subprocess
import sys
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts")]

import anneal
import anneal_boards as boards
import atlas48
from board import ContactBox
from compare_placement import eagle_model

ATLAS = ROOT / "examples/atlas48/board11-70x60/atlas48.brd"
TRIALS = ROOT / "output/annealing-offboard"
OUT = ROOT / "output/annealing-routed"
PLANES = ("GND", "V3V3", "V12")
KEEPOUT = (7, 44, 24, 49)
ANALOG = (1, 28.8, 21, 43.9)
FILTERS = {f"R{i}" for i in range(11, 15)} | {f"C{i}" for i in range(16, 20)} | {"U6", "U7", "C25", "C26"}
OPAMP = ["OUTA", "INA-", "INA+", "V-", "INB+", "INB-", "OUTB", "V+"]


def atlas_xml():
    return ET.parse(ATLAS).find("drawing/board")


def bypass_targets(xml):
    """{cap: "U1.VDD1"} from the BYPASS_FOR attributes on the board."""
    return {e.get("name"): a.get("value") for e in xml.findall("elements/element")
            for a in e.findall("attribute") if a.get("name") == "BYPASS_FOR"}


def atlas_model():
    """The 70 x 60 mm board for the simulator. Its input positions are the by-function layout."""
    xml = atlas_xml()
    b = eagle_model(xml)
    w, h = b.outline[2:]
    holes = [(float(q.get("x")), float(q.get("y")), float(q.get("drill"))/2) for q in xml.findall("plain/hole")]
    static = [(3, KEEPOUT)] + [(3, (x-2.6, y-2.6, x+2.6, y+2.6)) for x, y, _ in holes]
    parts, locks, masks = [], [], {}
    for i, e in b.elements.items():
        package = b.packages[i]["name"]
        bw, bh = atlas48.bounds(package)
        box = (-bw, -bh, bw, bh)
        b.exclude_boxes[i] = [ContactBox(*box)]
        locked = e.name.startswith("J")
        if locked:
            locks.append(e.name)
            static.append((3, boards.placed_rect(e, box)))
        masks[i] = 1
        parts.append(dict(name=e.name, package=package, locked=locked, bbox=box, angle=e.angle, x=e.x, y=e.y,
                          pads=boards.pad_rects(b, i), bottom=False,
                          through=package.startswith(("HDR", "REG", "RELAY")), distributed=False))
    p = boards.FixturePlacer(b, [], .12, .35, only=["*"], locked=locks, grid_step=.05,
                             include_nets=["*"], poured=set(PLANES))
    p.ignore = {sid for sid, name in b.signals.items() if name in PLANES}
    p.configure(masks, static)
    x0, y0, x1, y1 = ANALOG
    outside = [(0, 0, x0, h), (x1, 0, w, h), (x0, 0, x1, y0), (x0, y1, x1, h)]
    for i in p.movable:
        p.fixed[i].extend(outside if b.elements[i].name in FILTERS else [ANALOG])
    p.targets = anneal.pairs(p, [f"{c}={t.split('.')[0]}" for c, t in bypass_targets(xml).items()])
    ids = {i: k for k, i in enumerate(b.elements)}
    nets, names = [], []
    for sid, pins in p.net_pads.items():
        if sid not in p.ignore and len(pins) > 1:
            names.append(b.signals[sid])
            nets.append([[ids[q.element_id], round(q.x-p.orig[q.element_id][0], 6),
                          round(q.y-p.orig[q.element_id][1], 6)] for q in pins])
    outline = [[float(q.get(k, 0)) for k in ("x1", "y1", "x2", "y2", "curve")] for q in xml.findall("plain/wire[@layer='20']")]
    return p, dict(key="atlas48", title="Atlas-48", locks=sorted(locks), parts=parts, holes=holes, outline=outline,
                   bounds=b.outline, nets=nets, names=names, original=p.airwire(p.orig), movable=len(p.movable),
                   gap=p.clearance, restrict=[KEEPOUT], analog=ANALOG)


def simulate(workers=6):
    OUT.mkdir(parents=True, exist_ok=True)
    with ProcessPoolExecutor(max_workers=workers) as pool:
        jobs = [pool.submit(boards.run, "atlas48", None, OUT, seed, 40000, offboard=True, model=atlas_model) for seed in boards.SEEDS]
        rows = [job.result() for job in jobs]
    (OUT / "atlas48-trials.json").write_text(json.dumps(rows, indent=2), encoding="utf-8")
    return rows


# ----- from a layout to router input -------------------------------------------------

GRID = .05
# The saved trials do not carry each design's own rules, so the ten older boards share
# common ones: 0.2 mm tracks, 0.15 mm next to pads under 0.36 mm, 0.15 mm gaps, 0.6 mm vias,
# 0.25 mm to the edge and holes. Atlas-48 uses its own rules and track widths.
COMMON = dict(widths=[.2, .15], gap=.15, via=.6, drill=.3, pad_gap=.1, edge=.25, ring=.6, fine=.36)
ATLAS_RULES = dict(widths=[.2, .25, .28, .45, .6, .8], gap=.1524, via=.651, drill=.3, pad_gap=.1524, edge=1.016, ring=.7064, fine=0)
ATLAS_CLASS = {"V5": 3, "AVDD": 3, "V3V3": 3, "GND": 3, "OUT1": 3, "OUT2": 3, "V12": 4, "OUT3": 4, "OUT4": 5}
SLACK = .01


def turn(x, y, degrees):
    a = math.radians(degrees)
    return x*math.cos(a)-y*math.sin(a), x*math.sin(a)+y*math.cos(a)


def flatten(outline):
    """Outline wires as straight pieces, arcs cut every 7.5 degrees or finer."""
    out = []
    for x1, y1, x2, y2, curve in outline:
        if not curve:
            out.append((x1, y1, x2, y2))
            continue
        k = .5/math.tan(math.radians(curve)/2)
        cx, cy = (x1+x2)/2-(y2-y1)*k, (y1+y2)/2+(x2-x1)*k
        r, a = math.hypot(x1-cx, y1-cy), math.atan2(y1-cy, x1-cx)
        n = max(2, math.ceil(abs(curve)/7.5))
        pts = [(cx+r*math.cos(a+math.radians(curve)*i/n), cy+r*math.sin(a+math.radians(curve)*i/n)) for i in range(n+1)]
        pts[0], pts[-1] = (x1, y1), (x2, y2)
        out.extend((*p, *q) for p, q in zip(pts, pts[1:]))
    return out


def geometry(record, poses):
    """Pads, nets and obstacles of one layout. Pads without a listed net block every net."""
    parts, x0, y0 = record["parts"], *record["bounds"][:2]
    atlas = "names" in record
    pads, index = [], {}
    for i, (part, (x, y, r)) in enumerate(zip(parts, poses, strict=True)):
        deg = part["angle"]+r
        side = 2 if part["bottom"] else 1
        # The trials say whether a part has any plated holes, not which pads do. A part with
        # narrow pads mixes both kinds, so its pads are only reached from its own side.
        drilled = part["through"] and all(min(c-a, d-b) >= .7 for a, b, c, d in part["pads"])
        for k, (a, b, c, d) in enumerate(part["pads"]):
            dx, dy = turn((a+c)/2, (b+d)/2, deg)
            index[i, k] = len(pads)
            pads.append(dict(part=i, pad=k, x=x+dx-x0, y=y+dy-y0, w=(c-a)/2, h=(d-b)/2, deg=deg % 180, round=int(atlas and part["through"]),
                             layers=3 if part["through"] else side, access=3 if drilled else side, net=0))
    nets = []
    for n, pins in enumerate(record["nets"], 1):
        got = []
        for i, dx, dy in pins:
            lx, ly = turn(dx, dy, -parts[i]["angle"])
            hit = [k for k, (a, b, c, d) in enumerate(parts[i]["pads"]) if math.hypot((a+c)/2-lx, (b+d)/2-ly) < .02]
            hit = hit or [k for k, (a, b, c, d) in enumerate(parts[i]["pads"]) if a <= lx <= c and b <= ly <= d]
            if len(hit) != 1:
                raise ValueError(f"{record['key']} {parts[i]['name']}: {len(hit)} pads for a net pin")
            q = pads[index[i, hit[0]]]
            if q["net"] not in (0, n):
                raise ValueError("Two nets on one pad")
            q["net"] = n
            got.append(index[i, hit[0]])
        nets.append(dict(name=record["names"][n-1] if atlas else f"N{n}", id=n, pins=sorted(set(got)), cls=0, neck=0 if atlas else 1, area=1, plane=0))
    g = dict(size=[record["bounds"][2]-x0, record["bounds"][3]-y0], origin=[x0, y0], pads=pads, nets=nets,
             outline=[(a-x0, b-y0, c-x0, d-y0) for a, b, c, d in flatten(record["outline"])],
             holes=[(x-x0, y-y0, r) for x, y, r in record["holes"]], keep=[], area=[], rules=COMMON)
    if atlas:
        atlas_nets(g, record)
    return g


def atlas_nets(g, record):
    """Track widths, the analog area and a drop to its inner plane for every surface pad on a rail."""
    xml = atlas_xml()
    g.update(rules=ATLAS_RULES, keep=[tuple(record["restrict"][0])], area=[tuple(record["analog"])])
    usb = {s.get("name") for s in xml.findall("signals/signal") if s.get("class") == "2"}
    quiet = {f"AIN{i}" for i in range(1, 5)} | {f"AIN{i}_F" for i in range(1, 5)} | {f"ADC{i}" for i in range(1, 5)} | {"GND", "AVDD"}

    def dress(net):
        c = ATLAS_CLASS.get(net["name"], 1 if net["name"] in usb else 0)
        return dict(net, cls=c, neck=2 if c == 3 else c, area=int(net["name"] in quiet))

    g["nets"] = [dress(n) for n in g["nets"]]
    order = {p["name"]: i for i, p in enumerate(record["parts"])}
    where = {(q["part"], q["pad"]): k for k, q in enumerate(g["pads"])}
    for s in xml.findall("signals/signal"):
        if s.get("name") not in PLANES:
            continue
        nid = len(record["nets"])+1+PLANES.index(s.get("name"))
        for c in s.findall("contactref"):
            k = where[order[c.get("element")], int(c.get("pad"))-1]
            g["pads"][k]["net"] = nid
            if g["pads"][k]["layers"] != 3:
                g["nets"].append(dress(dict(name=s.get("name"), id=nid, pins=[k], plane=1)))


def router_input(g):
    r = g["rules"]
    out = [f"board {GRID} {g['size'][0]} {g['size'][1]}",
           f"rules {r['gap']+SLACK} {r['via']/2} {r['pad_gap']+SLACK} {r['edge']+SLACK} {r['edge']+SLACK} {r['ring']} {r['fine']}",
           f"widths {len(r['widths'])} " + " ".join(map(str, r["widths"]))]
    for tag, rows in (("seg", g["outline"]), ("hole", g["holes"]), ("keep", g["keep"]), ("area", g["area"])):
        out += [f"{tag} " + " ".join(f"{v:.6f}" for v in row) for row in rows]
    for q in g["pads"]:
        w = min(q["w"], q["h"]) if q["round"] else q["w"]
        out.append(f"pad {q['net']} {q['layers']} {q['access']} {q['x']:.6f} {q['y']:.6f} {w:.6f} {q['h']:.6f} {q['deg']} {q['round']}")
    for n in g["nets"]:
        out.append(f"net {n['name']} {n['id']} {n['cls']} {n['neck']} {n['area']} {n['plane']} {len(n['pins'])} " + " ".join(map(str, n["pins"])))
    return "\n".join(out)+"\n"


def connections(g):
    return sum(1 if n["plane"] else len(n["pins"])-1 for n in g["nets"])


def layouts():
    """(id, record, poses) for the best trial of each board, plus Atlas-48 as placed by function."""
    for key in [*boards.FIXTURES, "atlas48"]:
        folder = OUT if key == "atlas48" else TRIALS
        runs = json.loads((folder / ("atlas48-trials.json" if key == "atlas48" else "runs.json")).read_text(encoding="utf-8"))
        best = min((r for r in runs if r["key"] == key and "final" in r), key=lambda r: (r["final"], r["seed"]))
        record = json.loads((folder / f"{key}-{best['seed']}.json").read_text(encoding="utf-8"))
        yield key, record, record["frames"][-1]["poses"]
        if key == "atlas48":
            yield "atlas48-by-function", record, [[p["x"], p["y"], 0] for p in record["parts"]]


# ----- reading and checking a finished route -----------------------------------------

def read_log(path):
    """[("lay", net, paths, vias, open) or ("clash", nets)] in the order they happened, and the last state."""
    events, state, walled = [], {}, []
    for line in Path(path).read_text().splitlines():
        v = line.split()
        if v[0] == "lay":
            q = list(map(int, v[1:]))
            net, n, k, paths = q[0], q[1], 2, []
            for _ in range(n):
                m = q[k]
                paths.append([tuple(q[k+1+4*i:k+5+4*i]) for i in range(m)])
                k += 1+4*m
            vias = [tuple(q[k+1+2*i:k+3+2*i]) for i in range(q[k])]
            events.append(("lay", net, paths, vias, q[-1]))
            state[net] = events[-1]
        elif v[0] == "clash":
            events.append(("clash", list(map(int, v[2:]))))
        elif v[0] == "walled":
            walled = list(map(int, v[2:]))
    return events, state, walled


def seg_seg(a, b, c, d):
    def point(p, q, r):
        dx, dy = r[0]-q[0], r[1]-q[1]
        m = dx*dx+dy*dy
        t = max(0, min(1, ((p[0]-q[0])*dx+(p[1]-q[1])*dy)/m)) if m else 0
        return math.hypot(p[0]-q[0]-t*dx, p[1]-q[1]-t*dy)

    def side(p, q, r):
        return (q[0]-p[0])*(r[1]-p[1])-(q[1]-p[1])*(r[0]-p[0])

    if side(a, b, c)*side(a, b, d) < 0 and side(c, d, a)*side(c, d, b) < 0:
        return 0.
    return min(point(a, c, d), point(b, c, d), point(c, a, b), point(d, a, b))


def seg_box(a, b, w, h):
    """Distance from a segment to the centred box +-w, +-h."""
    if any(abs(x) <= w and abs(y) <= h for x, y in (a, b)):
        return 0.
    c = [(-w, -h), (w, -h), (w, h), (-w, h)]
    return min(seg_seg(a, b, c[i], c[i-1]) for i in range(4))


def joined_pins(g, state, bad=None):
    """Pins of every net grouped by the copper that really touches them. One group per net means done."""
    r, bad = g["rules"], [] if bad is None else bad
    joined = {}

    def find(k):
        joined.setdefault(k, k)
        while joined[k] != k:
            joined[k] = joined[joined[k]]
            k = joined[k]
        return k

    def in_pad(q, x, y):
        a, b = turn(x-q["x"], y-q["y"], -q["deg"])
        return math.hypot(a, b) <= min(q["w"], q["h"])+1e-6 if q["round"] else abs(a) <= q["w"]+1e-6 and abs(b) <= q["h"]+1e-6

    for n, net in enumerate(g["nets"]):
        _, _, paths, holes, _ = state.get(n, (0, 0, [], [], 0))
        for x, y in holes:
            joined[find((n, x, y, 0))] = find((n, x, y, 1))
        runs = []
        for path in paths:
            for (x1, y1, l1, w), (x2, y2, l2, _) in zip(path, path[1:]):
                joined[find((n, x1, y1, l1))] = find((n, x2, y2, l2))
                if (x1, y1) == (x2, y2):
                    if (x1, y1) not in holes:
                        bad.append(("layer change without a via", net["name"]))
                    continue
                if l1 != l2:
                    bad.append(("track jumps layers", net["name"]))
                if r["widths"][w] < r["widths"][net["neck"]]-1e-9:
                    bad.append(("track too narrow", net["name"]))
                runs.append((x1, y1, x2, y2, l1))
        # A path may start in the middle of an earlier one: join every end that lies on a run.
        for x, y, l in {(q[k][0], q[k][1], q[k][2]) for q in paths for k in (0, -1)}:
            for x1, y1, x2, y2, l1 in runs:
                if l == l1 and (x2-x1)*(y-y1) == (y2-y1)*(x-x1) and min(x1, x2) <= x <= max(x1, x2) and min(y1, y2) <= y <= max(y1, y2):
                    joined[find((n, x, y, l))] = find((n, x1, y1, l1))
        for k in net["pins"]:
            q = g["pads"][k]
            for path in paths:
                for x, y, l, _ in (path[0], path[-1]):
                    if q["access"] >> l & 1 and in_pad(q, x*GRID, y*GRID):
                        joined[find((n, x, y, l))] = find((n, "pad", k))
    if len(g["nets"]) == 1 and not g["nets"][0]["plane"]:
        groups = defaultdict(list)
        for k in g["nets"][0]["pins"]:
            groups[find((0, "pad", k))].append(k)
        return list(groups.values())
    made = 0
    for n, net in enumerate(g["nets"]):
        roots = {find((n, "pad", k)) for k in net["pins"]}
        if net["plane"]:
            made += any(find((n, x, y, 0)) in roots for x, y in state.get(n, (0, 0, [], []))[3])
        else:
            made += len(net["pins"])-len(roots)

    return made


def check(g, state):
    """Exact check that shares nothing with the router. Returns (problems, metrics)."""
    r, bad = g["rules"], []
    made = joined_pins(g, state, bad)
    copper, vias = [], []          # (net id, layer, a, b, half width) and (net id, x, y)
    for n, net in enumerate(g["nets"]):
        _, _, paths, holes, _ = state.get(n, (0, 0, [], [], 0))
        vias += [(net["id"], x*GRID, y*GRID) for x, y in holes]
        for path in paths:
            for (x1, y1, l, w), (x2, y2, _, _) in zip(path, path[1:]):
                if (x1, y1) != (x2, y2):
                    copper.append((net["id"], l, (x1*GRID, y1*GRID), (x2*GRID, y2*GRID), r["widths"][w]/2))
    length = sum(math.dist(c[2], c[3]) for c in copper)

    def in_pad(q, x, y):
        a, b = turn(x-q["x"], y-q["y"], -q["deg"])
        return math.hypot(a, b) <= min(q["w"], q["h"])+1e-6 if q["round"] else abs(a) <= q["w"]+1e-6 and abs(b) <= q["h"]+1e-6

    # gaps: tracks and vias against pads, other tracks and vias of other nets
    size = 2.
    cells = defaultdict(list)

    def spread(kind, item, x0, y0, x1, y1):
        for i in range(int(x0//size), int(x1//size)+1):
            for j in range(int(y0//size), int(y1//size)+1):
                cells[i, j].append((kind, item))

    reach = .5
    for k, (_, _, a, b, h) in enumerate(copper):
        spread("t", k, min(a[0], b[0])-h-reach, min(a[1], b[1])-h-reach, max(a[0], b[0])+h+reach, max(a[1], b[1])+h+reach)
    for k, (_, x, y) in enumerate(vias):
        spread("v", k, x-1, y-1, x+1, y+1)
    for k, q in enumerate(g["pads"]):
        e = math.hypot(q["w"], q["h"])
        spread("p", k, q["x"]-e, q["y"]-e, q["x"]+e, q["y"]+e)
    vr, done, tight = r["via"]/2, set(), 9.

    def pad_gap(q, a, b):
        a, b = turn(a[0]-q["x"], a[1]-q["y"], -q["deg"]), turn(b[0]-q["x"], b[1]-q["y"], -q["deg"])
        return seg_seg(a, b, (0, 0), (0, 0))-min(q["w"], q["h"]) if q["round"] else seg_box(a, b, q["w"], q["h"])

    for items in cells.values():
        for s, one in enumerate(items):
            for two in items[s+1:]:
                pair = (one, two) if one[0] >= two[0] else (two, one)       # v, t, p
                if pair in done or pair[0][0] == "p":
                    continue
                done.add(pair)
                (ka, i), (kb, j) = pair
                if ka == "v" and kb == "v":
                    a, b = vias[i], vias[j]
                    d = math.dist(a[1:], b[1:])
                    if d < r["drill"]+r["gap"]-1e-6 and d > 1e-6:
                        bad.append(("drills too close", round(d, 3)))
                    if a[0] != b[0]:
                        tight = min(tight, d-2*vr)
                        if d-2*vr < r["gap"]-1e-6:
                            bad.append(("via to via", round(d-2*vr, 3)))
                    continue
                if ka == "v":
                    a = (vias[i][0], (0, 1), vias[i][1:], vias[i][1:], vr)
                else:
                    a = (copper[i][0], (copper[i][1],), *copper[i][2:])
                if kb == "t":
                    b = copper[j]
                    if a[0] == b[0] or b[1] not in a[1]:
                        continue
                    d = seg_seg(a[2], a[3], b[2], b[3])-a[4]-b[4]
                    need = r["gap"]
                else:
                    q = g["pads"][j]
                    if not any(q["layers"] >> l & 1 for l in a[1]):
                        continue
                    d, need = pad_gap(q, a[2], a[3])-a[4], r["gap"]
                    if q["net"] == a[0]:
                        if ka == "t":
                            continue
                        need = r["pad_gap"]
                if d < need-1e-6:
                    bad.append(("gap", ka+kb, round(d, 3), tuple(round(v, 2) for v in a[2])))
                tight = min(tight, d) if not (kb == "p" and g["pads"][j]["net"] == a[0]) else tight

    # edge, holes and reserved areas; a track may start inside its own pad where that is closer to the edge
    def inside(x, y):
        c = False
        for x1, y1, x2, y2 in g["outline"]:
            if (y1 > y) != (y2 > y) and x < (x2-x1)*(y-y1)/(y2-y1)+x1:
                c = not c
        return c

    own = defaultdict(list)
    for q in g["pads"]:
        own[q["net"]].append(q)
    names = {n["id"]: n for n in g["nets"]}
    for net, a, b, h, via in [(c[0], c[2], c[3], c[4], 0) for c in copper]+[(v[0], v[1:], v[1:], vr, 1) for v in vias]:
        near = min(min((seg_seg(a, b, q[:2], q[2:]) for q in g["outline"]), default=9),
                   min((seg_seg(a, b, q[:2], q[:2])-q[2] for q in g["holes"]), default=9))
        if near-h < r["edge"]-1e-6 or not inside(*a) or not inside(*b):
            steps = max(1, int(math.dist(a, b)/.02))
            for i in range(steps+1):
                x, y = a[0]+(b[0]-a[0])*i/steps, a[1]+(b[1]-a[1])*i/steps
                if not via and any(in_pad(q, x, y) for q in own[net]):
                    continue
                d = min(min(seg_seg((x, y), (x, y), q[:2], q[2:]) for q in g["outline"]), min((math.dist((x, y), q[:2])-q[2] for q in g["holes"]), default=9))
                if d-h < r["edge"]-1e-6 or not inside(x, y):
                    bad.append(("edge or hole", round(d-h, 3), (round(x, 2), round(y, 2))))
                    break
        for zone, closed in ((g["keep"], True), (g["area"], not names[net]["area"])):
            for x0, y0, x1, y1 in zone if closed else ():
                if seg_box((a[0]-(x0+x1)/2, a[1]-(y0+y1)/2), (b[0]-(x0+x1)/2, b[1]-(y0+y1)/2), (x1-x0)/2, (y1-y0)/2)-h < 1e-6:
                    bad.append(("reserved area", names[net]["name"]))
    total = connections(g)
    return bad, dict(made=made, open=total-made, total=total, mm=round(length, 1), vias=len(vias), tightest=round(tight, 4),
                     drops=sum(1 for n, net in enumerate(g["nets"]) if net["plane"] and state.get(n, (0, 0, 0, []))[3]))


def bypass(g, record):
    """Straight distance from each cap's supply pad to the chip pin it serves."""
    order = {p["name"]: i for i, p in enumerate(record["parts"])}
    at = {(q["part"], q["pad"]): (q["x"], q["y"]) for q in g["pads"]}
    out = {}
    for cap, target in bypass_targets(atlas_xml()).items():
        chip, pin = target.split(".", 1)
        names = OPAMP if chip in ("U6", "U7") else atlas48.MODELS[record["parts"][order[chip]]["package"]]
        out[cap] = math.dist(at[order[cap], 0], at[order[chip], names.index(pin)])
    return out


# ----- running the router ------------------------------------------------------------

def shell(path):
    path = Path(path).resolve()
    return f"/mnt/{path.drive[0].lower()}{path.as_posix()[2:]}" if sys.platform == "win32" else str(path)


def linux(*command):
    return (["wsl.exe", "-d", "Ubuntu", "--"] if sys.platform == "win32" else [])+list(command)


def route_all(seconds, seeds, workers, only=None, via=4.5, bend=6):
    """Every layout gets the same router, the same seeds and the same time."""
    work = OUT / "work"
    work.mkdir(parents=True, exist_ok=True)
    solver = "/tmp/anneal_route"
    subprocess.run(linux("g++", "-std=c++20", "-O3", "-march=native", "-o", solver, shell(ROOT / "scripts/anneal_route.cpp")), check=True)
    plans = {key: (record, geometry(record, poses)) for key, record, poses in layouts() if not only or key in only}
    for key, (_, g) in plans.items():
        (work / f"{key}.in").write_text(router_input(g), encoding="utf-8", newline="\n")

    def one(job):
        key, seed = job
        log = work / f"{key}.{seed}.log"
        subprocess.run(linux(solver, shell(work / f"{key}.in"), shell(log), str(seed), str(via), str(bend), str(seconds)), check=True, capture_output=True)
        return key, seed, log

    best, trials = {}, []
    with ThreadPoolExecutor(workers) as pool:
        for key, seed, log in pool.map(one, [(k, s) for s in seeds for k in plans]):
            events, state, walled = read_log(log)
            problems, m = check(plans[key][1], state)
            trials.append(dict(layout=key, seed=seed, problems=len(problems), **m))
            print(key, seed, "PROBLEMS" if problems else "checked", problems[:3], m, flush=True)
            rank = m["open"], m["mm"]+3*m["vias"]
            if not problems and (key not in best or rank < best[key][0]):
                best[key] = rank, seed, events, state, walled, m
    saved = OUT / "route-trials.json"
    kept = [r for r in json.loads(saved.read_text(encoding="utf-8")) if r["layout"] not in plans] if only and saved.exists() else []
    saved.write_text(json.dumps(kept+trials, indent=1), encoding="utf-8")
    for key, (_, seed, events, state, walled, m) in best.items():
        record, g = plans[key]
        page = pack(g, events, state, walled, m, seed)
        if key.startswith("atlas48"):
            page["bypass"] = round(sum(bypass(g, record).values()), 2)
        (OUT / f"{key}.route.json").write_text(json.dumps(page, separators=(",", ":")), encoding="utf-8")
    if len(best) != len(plans):
        raise RuntimeError(f"No clean route for {sorted(set(plans)-set(best))}")


def pack(g, events, state, walled, m, seed):
    """What the page replays: every step the router logged, in order."""
    steps = [[e[1], e[4], [[v for p in path for v in p] for path in e[2]], [v for h in e[3] for v in h]] if e[0] == "lay" else [-1, *e[1]]
             for e in events]
    laid = sum(e[0] == "lay" for e in events)
    r = g["rules"]
    return dict(seed=seed, grid=GRID, origin=g["origin"], widths=r["widths"], via=r["via"], drill=r["drill"], gap=r["gap"],
                conns=[1 if n["plane"] else len(n["pins"])-1 for n in g["nets"]], total=m["total"], walled=len(walled),
                ms=9000+min(5000, 5*laid), end={k: m[k] for k in ("made", "open", "mm", "vias", "drops")},
                gaps=missing(g, state), events=steps)


def missing(g, state):
    """Shortest straight line for each connection that was not made, in board coordinates."""
    out, (ox, oy) = [], g["origin"]
    for n, net in enumerate(g["nets"]):
        if not state.get(n, (0, 0, 0, 0, 1))[4] or net["plane"]:
            continue
        one = dict(g, nets=[net])
        groups = joined_pins(one, {0: state[n]})
        while len(groups) > 1:
            d, i, a, b = min((math.dist((g["pads"][p]["x"], g["pads"][p]["y"]), (g["pads"][q]["x"], g["pads"][q]["y"])), i, p, q)
                             for i, other in enumerate(groups[1:], 1) for p in groups[0] for q in other)
            out.append([round(v, 3) for k in (a, b) for v in (g["pads"][k]["x"]+ox, g["pads"][k]["y"]+oy)])
            groups[0] += groups.pop(i)
    return out


# ----- the page ----------------------------------------------------------------------

def build():
    """The replay page: the saved trials of each board, then the routing of its best layout."""
    found = []
    for key in [*boards.FIXTURES, "atlas48"]:
        folder = OUT if key == "atlas48" else TRIALS
        runs = json.loads((folder / ("atlas48-trials.json" if key == "atlas48" else "runs.json")).read_text(encoding="utf-8"))
        trials = sorted((r for r in runs if r["key"] == key), key=lambda r: (r.get("final", math.inf), r["seed"]))
        saved, failed, board = [], [], None
        for trial in trials:
            if "error" in trial:
                failed.append(trial["seed"])
                continue
            record = json.loads((folder / f"{key}-{trial['seed']}.json").read_text(encoding="utf-8"))
            saved.append(dict(seed=trial["seed"], frames=record.pop("frames")))
            board = board or record
        board.update(runs=saved, failed=failed, routes=[json.loads((OUT / f"{key}.route.json").read_text(encoding="utf-8"))])
        if key == "atlas48":
            board.update(labels=["Placed by function", "Simulated"], planes=list(PLANES))
            board["routes"].append(json.loads((OUT / "atlas48-by-function.route.json").read_text(encoding="utf-8")))
        if key == "motor-shield":
            board["remark"] = "This board has a bottom-side keepout that the saved trials lack, so the route ignores it."
        found.append(board)
    template = (ROOT / "scripts/anneal_view.html").read_text(encoding="utf-8")
    packed = json.dumps(dict(boards=found), separators=(",", ":")).replace("<", "\\u003c")
    page = template.replace("/*PLACEMENT_DATA*/", packed).encode()
    (OUT / "index.html").write_bytes(page)
    return page


def live(key, seed, send):
    """The Run annealing button. Boards 1 to 10 need their source file for a new run."""
    if key == "atlas48":
        boards.run(key, None, OUT, seed, 40000, send, model=atlas_model)
        return
    source = ROOT / "output/eagle-tests" / f"{key}.brd"
    if key not in boards.FIXTURES or not source.exists():
        raise ValueError("The source file for this board is not on this computer. python scripts/fetch_eagle.py downloads it.")
    boards.run(key, source, OUT, seed, 40000, send)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--simulate", action="store_true")
    ap.add_argument("--route", action="store_true")
    ap.add_argument("--serve", action="store_true")
    ap.add_argument("--only", nargs="+", metavar="LAYOUT", help="route just these, for example metro328 or atlas48-by-function")
    ap.add_argument("--seconds", type=int, default=240, help="router time per layout and seed")
    ap.add_argument("--seeds", type=int, nargs="+", default=[1, 2, 3, 4, 5, 6])
    ap.add_argument("--workers", type=int, default=14)
    ap.add_argument("--port", type=int, default=8173)
    args = ap.parse_args()
    if args.simulate:
        for row in simulate():
            print(row)
    if args.route:
        route_all(args.seconds, args.seeds, args.workers, args.only)
    if args.simulate and not args.route:
        return
    page = build()
    print(OUT / "index.html", f"{len(page)/1e6:.1f} MB")
    if args.serve:
        from anneal_feather import serve
        serve(page, args.port, live)


if __name__ == "__main__":
    main()
