"""Set the >NAME / >VALUE text of existing footprints: size, ratio, font, centring and distance.

Run from the repo root, with the library as Fusion's active tab. No mouse needed.

    python .claude/skills/fusion-library-part/footprint_text.py --lib LIB R-0603 R-0805 --dry-run
    python .claude/skills/fusion-library-part/footprint_text.py --lib LIB R-0603 R-0805 --images

The name goes above the part, centred on its bottom edge. The value goes below, centred on its top
edge. Both are centred between the pads, at the same distance: the largest of
  pad edge + 0.20      (0.05 mask opening + 0.15 silkscreen to opening)
  courtyard edge + 0.025
  silkscreen edge + 0.15, counting only silkscreen above or below the text itself
rounded up to 0.005 mm. Nothing is saved. Every footprint in the library is read before and after;
any difference other than the planned one is an error.
"""
import argparse
import json
import math
import os
import sys
import time

sys.path.insert(0, os.path.join(os.getcwd(), "src"))
from bridge import FusionBridge  # noqa: E402

IU = 320000  # internal units per mm
PAD_GAP, COURTYARD_GAP, SILK_GAP, STEP = 0.20, 0.025, 0.15, 0.005

PRE = """
import adsk.core, adsk.electron, json, math
def _lib():
    app = adsk.core.Application.get(); d = app.activeDocument
    if d.name != %r or d.objectType != 'adsk::electron::LibraryDocument':
        raise RuntimeError('the active tab is ' + d.name)
    return app, adsk.electron.Library.cast(app.activeProduct)
_it = lambda c: [c.item(i) for i in range(c.count)]
_ly = lambda o: int(getattr(o.layer, 'number', o.layer))
"""

SNAPSHOT = """
def run(_context=None):
    app, lib = _lib(); o = {}
    for p in _it(lib.packages):
        o[p.name] = {'texts': [[t.value, _ly(t), t.size, t.ratio, int(t.font), t.x, t.y, t.angle, int(t.align),
                                t.mirror, t.spin] for t in _it(p.texts)],
                     'counts': [p.smds.count, p.pads.count, p.wires.count, p.rectangles.count, p.circles.count,
                                p.holes.count, p.polyShapes.count]}
    print(json.dumps(o))
"""

GEOMETRY = """
def run(_context=None):
    app, lib = _lib(); M = 320000.0; o = {}
    for n in %r:
        p = lib.packages.itemByName(n)
        if not p or p.name != n: raise RuntimeError('no footprint ' + n)
        o[n] = {'smds': [[s.x/M, s.y/M, s.width/M, s.height/M, s.angle] for s in _it(p.smds)],
                'pads': [[s.x/M, s.y/M, s.diameter/M] for s in _it(p.pads)],
                'wires': [[_ly(w), w.x1/M, w.y1/M, w.x2/M, w.y2/M, w.width/M, w.curve] for w in _it(p.wires)],
                'rects': [[_ly(r), r.x1/M, r.y1/M, r.x2/M, r.y2/M, r.angle] for r in _it(p.rectangles)],
                'circles': [[_ly(c), c.x/M, c.y/M, c.radius/M, c.width/M] for c in _it(p.circles)],
                'unmeasured': [t.value for t in _it(p.texts) if _ly(t) == 21 and not t.value.startswith('>')]
                              + ['polygon' for q in _it(p.polyShapes) if _ly(q) in (21, 39)]}
    print(json.dumps(o))
"""

APPLY = """
def run(_context=None):
    app, lib = _lib(); E = adsk.electron
    for n, (x, y0, y1, size, ratio) in %r.items():
        for t in _it(lib.packages.itemByName(n).texts):
            k = t.value.upper()
            if k not in ('>NAME', '>VALUE'): continue
            # enum members by value: 1 = proportional; align 1 = bottom centre, 7 = top centre
            t.size = size; t.ratio = ratio; t.angle = 0.0
            if int(t.font) != 1: t.font = 1
            a = 1 if k == '>NAME' else 7
            if int(t.align) != a: t.align = a
            t.x = x; t.y = y0 if k == '>NAME' else y1
"""


def wire_points(x1, y1, x2, y2, curve):
    """Points along a wire or an arc. Its end points alone are not enough: an arc bulges past them."""
    if not curve:
        return [(x1 + (x2 - x1) * i / 72, y1 + (y2 - y1) * i / 72) for i in range(73)]
    chord = math.hypot(x2 - x1, y2 - y1)
    half = math.radians(curve) / 2
    h = chord / 2 / math.tan(half)
    cx = (x1 + x2) / 2 - (y2 - y1) / chord * h
    cy = (y1 + y2) / 2 + (x2 - x1) / chord * h
    r, a0 = math.hypot(x1 - cx, y1 - cy), math.atan2(y1 - cy, x1 - cx)
    return [(cx + r * math.cos(a0 + 2 * half * i / 72), cy + r * math.sin(a0 + 2 * half * i / 72)) for i in range(73)]


def placement(g, size, name_chars=6):
    """(centre x, centre y, distance, what set it) in mm, from a footprint's geometry."""
    if not g["smds"] and not g["pads"]:
        raise ValueError("no pads")
    boxes = []
    for x, y, w, h, a in g["smds"]:
        c, s = abs(math.cos(math.radians(a))), abs(math.sin(math.radians(a)))
        boxes.append((x - (w * c + h * s) / 2, x + (w * c + h * s) / 2, y - (w * s + h * c) / 2, y + (w * s + h * c) / 2))
    boxes += [(x - d / 2, x + d / 2, y - d / 2, y + d / 2) for x, y, d in g["pads"]]
    cx = (min(b[0] for b in boxes) + max(b[1] for b in boxes)) / 2
    cy = (min(b[2] for b in boxes) + max(b[3] for b in boxes)) / 2
    cx, cy = round(cx, 4), round(cy, 4)
    reach = {"pads": max(max(cy - b[2], b[3] - cy) for b in boxes) + PAD_GAP}

    span = 2.55 * size + SILK_GAP  # half the width of ">VALUE" (measured on images), plus the gap
    name_span = 2.55 * size * name_chars / 6 + SILK_GAP

    def add(layer, y, half, x0, x1):
        key, gap = {39: ("courtyard", COURTYARD_GAP), 21: ("silkscreen", SILK_GAP)}.get(layer, (None, 0))
        s = name_span if y > cy else span
        if key == "silkscreen" and (max(x0, x1) + half < cx - s or min(x0, x1) - half > cx + s):
            return  # beside the text
        if key:
            reach[key] = max(reach.get(key, 0), abs(y - cy) + half + gap)

    for layer, x1, y1, x2, y2, w, curve in g["wires"]:
        for x, y in wire_points(x1, y1, x2, y2, curve):
            add(layer, y, w / 2, x, x)
    for layer, x1, y1, x2, y2, a in g["rects"]:
        if a % 180:
            if layer in (21, 39):
                raise ValueError("rotated rectangle on layer %d" % layer)
            continue
        add(layer, y1, 0, x1, x2)
        add(layer, y2, 0, x1, x2)
    for layer, x, y, r, w in g["circles"]:
        add(layer, y + r, w / 2, x - r, x + r)
        add(layer, y - r, w / 2, x - r, x + r)
    why = max(reach, key=reach.get)
    return cx, cy, math.ceil(round(reach[why] / STEP, 4)) * STEP, why


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("footprints", nargs="+")
    ap.add_argument("--lib", required=True, help="the library's document name")
    ap.add_argument("--size", type=float, default=0.6096)
    ap.add_argument("--ratio", type=int, default=21)
    ap.add_argument("--name-chars", type=int, default=6,
                    help="longest name to keep clear of silkscreen beside it, e.g. 3 for D12 next to a diode's +")
    ap.add_argument("--dry-run", action="store_true", help="show the plan, change nothing")
    ap.add_argument("--images", action="store_true", help="export a picture of each footprint to the Fusion scratch dir")
    a = ap.parse_args()

    b = FusionBridge()
    ex = lambda s: b.execute(PRE % a.lib + s)["message"]
    before = json.loads(ex(SNAPSHOT))
    geo = json.loads(ex(GEOMETRY % a.footprints))
    want, plan = json.loads(json.dumps(before)), {}
    for n in a.footprints:
        mine = [t for t in want[n]["texts"] if t[0].upper() in (">NAME", ">VALUE")]
        if sorted(t[0].upper() for t in mine) != [">NAME", ">VALUE"]:
            sys.exit(f"{n}: needs exactly one >NAME and one >VALUE; nothing changed")
        try:
            cx, cy, d, why = placement(geo[n], a.size, a.name_chars)
        except ValueError as e:
            sys.exit(f"{n}: {e}; place it by hand. Nothing changed")
        iu = lambda v: round(v * IU)
        plan[n] = (iu(cx), iu(cy + d), iu(cy - d), iu(a.size), a.ratio)
        for t in mine:
            name = t[0].upper() == ">NAME"
            t[2:9] = [plan[n][3], a.ratio, 1, plan[n][0], plan[n][1 if name else 2], 0.0, 1 if name else 7]
        note = f"  LOOK: not measured: {geo[n]['unmeasured']}" if geo[n]["unmeasured"] else ""
        same = "  (already so)" if want[n] == before[n] else ""
        print(f"{n}: centre {cx:.3f}, {cy:.3f}; text {d:.3f} from centre, set by {why}{same}{note}")
    if a.dry_run:
        return
    ex(APPLY % plan)
    after = json.loads(ex(SNAPSHOT))
    if after != want:
        sys.exit(f"MISMATCH in {[k for k in want if after.get(k) != want[k]]}: look before saving")
    print("read back: as planned, and no other footprint's text changed. Not saved.")
    if a.images:
        doc = b.document_identity()
        for n in a.footprints:
            out = f"{scratch()}/steinmetz_{n}.png"
            if os.path.exists(out):
                os.remove(out)
            r = b.execute_commands([f"EDIT '{n}.pac';", "WINDOW FIT;", f"EXPORT IMAGE '{out}' 1000;"],
                                   stop_on_error=True, expect_doc=doc)
            bad = [q for q in r["results"] if q["status"] or q["messages"]]
            time.sleep(0.5)
            print(out if not bad else f"{n}: {bad}")


def scratch():
    from bridge import fusion_scratch_dir
    return str(fusion_scratch_dir()).replace("\\", "/")


if __name__ == "__main__":
    main()
