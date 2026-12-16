"""Draw a diode or LED footprint in an open library, in one layout for all. Nothing is saved.

At 0 degrees: cathode pad C on the left, anode pad A on the right (JLCPCB's zero angle, IPC-7351). Silkscreen: a bar
outside the cathode pad, a + by the anode pad's corner, nothing else. Body, band and leads go on layer 51, the keepout
on 39. Then set the text with footprint_text.py --name-chars 3.

    python .claude/skills/fusion-library-part/two_pad_footprint.py --lib LIB spec.json

spec.json is a list; all sizes in mm:

    [{"name": "D-SOD-123", "description": "SOD-123, cathode left. Pads: <maker and document>",
      "pads": [1.20, 1.20, 2.20],            length, width, gap between them
      "body": [2.65, 1.85], "leads": [3.65, 1.05],   length, width; tip to tip, width
      "keepout": 0.18}]                      outside pads or body; 0.10 up to 0805 and SOD-323, 0.18 above

Unequal pads: "cathode": [x, length, width], "anode": [x, length, width] instead of "pads". Through-hole: add "drill",
and give round pads as "pads": [diameter, diameter, gap].
"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from library_edit import Library  # noqa: E402

NAME_EDGE = 0.93   # the + starts here or further out, so a 3-character name fits beside it


def wire(width, *points):
    return "WIRE %gmm %s;" % (width, " ".join("(%.4fmm %.4fmm)" % p for p in points))


def box(width, x, y):
    c = [(-x, -y), (x, -y), (x, y), (-x, y), (-x, -y)]
    return [wire(width, p, q) for p, q in zip(c, c[1:])]


def rect(x0, y0, x1, y1):
    return "RECT R0 (%.4fmm %.4fmm) (%.4fmm %.4fmm);" % (x0, y0, x1, y1)


def commands(s):
    """EAGLE commands for one footprint, and its keepout half size."""
    if "pads" in s:
        length, width, gap = s["pads"]
        c, a = (-(gap + length) / 2, length, width), ((gap + length) / 2, length, width)
    else:
        c, a = s["cathode"], s["anode"]
    if not (c[0] < 0 < a[0]):
        raise ValueError("%s: the cathode must be left of the origin" % s["name"])
    bx, by = s["body"][0] / 2, s["body"][1] / 2
    end_c, end_a, top_c, top_a = c[1] / 2 - c[0], a[0] + a[1] / 2, c[2] / 2, a[2] / 2
    arm, half = 0.25, 0.075
    px, py = max(end_a - 0.295, NAME_EDGE + arm + half), top_a + 0.20 + arm + half
    if px - arm - half < bx + 0.05:                       # over the body: lift it clear
        py = max(py, by + 0.10 + arm + half)
    bar = -(end_c + 0.05 + 0.15 + 0.125)                  # mask opening, gap, half the bar
    ko = s["keepout"] + 0.005
    kx, ky = max(end_c, end_a, bx) + ko, max(top_c, top_a, by) + ko
    out = ["EDIT '%s.pac';" % s["name"], "GRID MM;"]
    if s.get("drill"):
        out += ["CHANGE DRILL %gmm;" % s["drill"], "LAYER 1;"]
        out += ["PAD %gmm ROUND R0 '%s' (%gmm 0mm);" % (p[1], n, p[0]) for n, p in (("C", c), ("A", a))]
    else:
        out += ["LAYER 1;"] + ["SMD %gmm %gmm -0 R0 '%s' (%gmm 0mm);" % (p[1], p[2], n, p[0]) for n, p in (("C", c), ("A", a))]
    out += ["LAYER 21;", wire(.25, (bar, -top_c), (bar, top_c)), wire(.15, (px - arm, py), (px + arm, py)),
            wire(.15, (px, py - arm), (px, py + arm)), "LAYER 51;"]
    out += box(.1, bx, by) + [rect(-.7765 * bx, -by, -.6353 * bx, by)]
    tip, lw = s["leads"][0] / 2, s["leads"][1] / 2
    if tip > bx:
        out += [rect(-tip, -lw, -bx, lw), rect(bx, -lw, tip, lw)]
    out += ["LAYER 39;"] + box(.05, kx, ky)
    out += ["LAYER 25;", "TEXT '>NAME' R0 (0mm %gmm);" % (ky + 1), "LAYER 27;", "TEXT '>VALUE' R0 (0mm -%gmm);" % (ky + 1)]
    return out, (round(kx, 3), round(ky, 3))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--lib", required=True)
    ap.add_argument("spec")
    a = ap.parse_args()
    specs = json.load(open(a.spec, encoding="utf-8"))
    plans = [(s, *commands(s)) for s in specs]
    lib = Library(a.lib)
    state = lib.state()
    clash = [s["name"] for s in specs if s["name"].upper() in (n.upper() for n in state["footprints"])]
    if clash:
        sys.exit("already in the library: %s" % clash)
    for s, cmds, ko in plans:
        lib.run("def run(_context):\n    _lib().packages.add(%r, %r)\n    _emit(True)\n" % (s["name"], s["description"]))
        bad = [(r["command"], r["messages"]) for r in lib.commands(*cmds) if r["status"] or r["messages"]]
        if bad:
            sys.exit("STOP at %s: %s" % (s["name"], bad))
        state["footprints"] = sorted(state["footprints"] + [s["name"]])
        lib.expect(state, "drawing " + s["name"])
        print("%s drawn, keepout %g x %g" % (s["name"], 2 * ko[0], 2 * ko[1]))


if __name__ == "__main__":
    main()
