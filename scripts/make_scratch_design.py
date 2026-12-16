#!/usr/bin/env python3
"""Build a scratch Electronics design (schematic + unrouted board) for tests.

Creates a new design in a hub project, places the parts and nets of a small
built-in circuit through ``src/schematic.py`` (``Instances.add`` /
``Nets.addByPins``), creates the board, draws the outline, puts the parts down
in a deliberately naive row layout (connectors and ICs at given positions if
the circuit says so) and saves the design under ``--title``. The result is the
"before" state for ``steinmetz place`` / ``route`` / ``report`` runs.

    python scripts/make_scratch_design.py --title steinmetz-scratch-a
    python scripts/make_scratch_design.py --title steinmetz-scratch-b --circuit dual555
    python scripts/make_scratch_design.py --title steinmetz-scratch-c --library MYLIB

Parts: the NE555DR comes from the library ``IC``. The rest come from ``--library``
(or ``STEINMETZ_LIBRARY``), which must have these device sets and devices:
``R``, ``C`` and ``LED`` (``-0603``), ``CONN-02`` (``-0.1``), ``CONN-03`` (``-.100``)
and ``VREG`` (``-SOT-223``). Anything missing is listed and nothing is built.

Safety: the title must contain ``steinmetz``; the design is saved only into
``--project`` (default ``tmp``). Writes to new tabs check the document's
creation ID, type and hub before use. New documents come from command
definitions, which return before they have run, so each step is polled.

This is the one steinmetz script that **saves** a document - a new one that it
created itself. It never saves an existing design.
"""
from __future__ import annotations

import argparse
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import schematic
from bridge import FusionBridge, FusionError

IN = 25.4


def _stage(sfx: str, y0: float, out_conn: str) -> tuple[list, list, list, list]:
    """One NE555 astable + LED stage; ``sfx`` distinguishes copies."""
    n = lambda s: f"{s}{sfx}"
    parts = [
        (n("U2"), "IC", "NE555DR", "", None, 6.5, y0 - 0.2, 0),
        (n("R1"), "holla", "R", "-0603", "10k", 5.3, y0 + 0.6, 90),
        (n("R2"), "holla", "R", "-0603", "47k", 5.3, y0 - 0.2, 90),
        (n("C4"), "holla", "C", "-0603", "1uF", 5.3, y0 - 1.0, 0),
        (n("C5"), "holla", "C", "-0603", "10nF", 7.8, y0 - 1.0, 0),
        (n("R3"), "holla", "R", "-0603", "330R", 8.3, y0, 0),
        (n("D1"), "holla", "LED", "-0603", "GREEN", 9.0, y0, 0),
        (out_conn, "holla", "CONN-03", "-.100", "OUT", 10.0, y0, 180),
    ]
    nets = [
        (n("DISCH"), None, [n("R1") + ".1", n("R2") + ".2", n("U2") + ".DISCH"]),
        (n("THR"), None, [n("R2") + ".1", n("C4") + ".1", n("U2") + ".TRIG", n("U2") + ".THRES"]),
        (n("CV"), None, [n("U2") + ".CONT", n("C5") + ".1"]),
        (n("OUT"), None, [n("U2") + ".OUT", n("R3") + ".1", out_conn + ".2"]),
        (n("LED_A"), None, [n("R3") + ".2", n("D1") + ".A"]),
    ]
    gnd = [n("U2") + ".GND", n("C4") + ".2", n("C5") + ".2", n("D1") + ".C", out_conn + ".3"]
    v33 = [n("U2") + ".VCC", n("U2") + ".RESET", n("R1") + ".2", out_conn + ".1"]
    return parts, nets, gnd, v33


def circuit(name: str, library: str = "holla") -> dict:
    """``{"parts": [(name, lib, component, device, value, x_in, y_in, angle)],
    "nets": [(name, class, [pins])], "size": (w, h) mm, "fixed": {ref: (x, y, angle)}}``.

    ``ldo555`` is the probe pass's circuit (2-pin header -> AMS1117-3.3 ->
    NE555 astable -> LED -> 3-pin header; 13 parts, 8 nets). ``dual555`` adds
    a second 555 stage on the same supply (21 parts, 13 nets). ``library``
    replaces the library of every part except the NE555.
    """
    parts = [
        ("J1", "holla", "CONN-02", "-0.1", "VIN", 1.0, 4.0, 0),
        ("U1", "holla", "VREG", "-SOT-223", "AMS1117-3.3", 3.0, 4.0, 0),
        ("C1", "holla", "C", "-0603", "10uF", 2.0, 3.5, 0),
        ("C2", "holla", "C", "-0603", "10uF", 4.0, 3.5, 0),
        ("C3", "holla", "C", "-0603", "100nF", 4.5, 3.5, 0),
    ]
    gnd = ["J1.2", "U1.GND", "C1.2", "C2.2", "C3.2"]
    v33 = ["U1.VOUT", "C2.1", "C3.1"]
    nets = [("VIN", "PWR", ["J1.1", "U1.VIN", "C1.1"])]
    if name == "ldo555":
        stages = [("", 4.0, "J2")]
        size = (40.0, 25.0)
        fixed = {"J1": (4.0, 12.5, 90), "J2": (36.5, 12.5, 90),
                 "U1": (13.0, 14.0, 0), "U2": (25.5, 12.0, 0)}
    elif name == "dual555":
        stages = [("A", 4.0, "J2"), ("B", 1.0, "J3")]
        size = (50.0, 40.0)
        fixed = {"J1": (4.0, 20.0, 90), "J2": (46.5, 29.0, 90), "J3": (46.5, 11.0, 90),
                 "U1": (13.0, 21.5, 0), "U2A": (31.0, 29.0, 0), "U2B": (31.0, 11.0, 0)}
    else:
        raise SystemExit(f"unknown circuit {name!r} (ldo555, dual555)")
    for sfx, y0, conn in stages:
        p, n, g, v = _stage(sfx, y0, conn)
        parts += p
        nets += n
        gnd += g
        v33 += v
    nets += [("GND", "PWR", gnd), ("3V3", "PWR", v33)]
    parts = [(p[0], library if p[1] == "holla" else p[1], *p[2:]) for p in parts]
    return {"parts": parts, "nets": nets, "size": size, "fixed": fixed}


def _wait(bridge, what, test, timeout=60.0, every=0.4):
    t0 = time.monotonic()
    last = None
    while time.monotonic() - t0 < timeout:
        try:
            last = test()
        except FusionError as ex:        # document mid-creation: retry
            last = ex
        else:
            if last:
                return time.monotonic() - t0
        time.sleep(every)
    raise SystemExit(f"timed out waiting for {what}: last state {last!r}")


def _command(bridge, cid, *, expect_doc=None):
    bridge.run_json("def run(_context):\n"
                    f"    _emit(bool(_app.userInterface.commandDefinitions.itemById({cid!r}).execute()))\n",
                    expect_doc=expect_doc)


def _board_setup(bridge, spec, title, project, description, *, expect_doc):
    """Outline, grid, naive row layout, then saveAs. One execute call."""
    if (not isinstance(expect_doc, dict) or not expect_doc.get("creation")
            or expect_doc.get("type") != "adsk::electron::BoardDocument"
            or expect_doc.get("file") is not None):
        raise ValueError("expected a new unsaved board identity")
    w, h = spec["size"]
    names = [p[0] for p in spec["parts"]]
    body = "\n".join([
        "def run(_context):",
        "    b = _board()",
        "    doc = _app.activeDocument",
        f"    projects = [p for p in _items(_app.data.dataProjects) if p.name == {project!r}]",
        "    if len(projects) != 1 or doc.isSaved:",
        "        raise RuntimeError('ambiguous destination or existing board')",
        "    folder = projects[0].rootFolder",
        f"    w, h, fixed, names = {w!r}, {h!r}, {spec['fixed']!r}, {names!r}",
        "    if sorted(e.name for e in _items(b.elements)) != sorted(names):",
        "        raise RuntimeError('unexpected board contents')",
        f"    _expect({expect_doc!r})",
        "    b.grid.unit = _E.GridUnits.MMGridUnit",
        "    b.grid.unitdist = _E.GridUnits.MMGridUnit",
        "    b.grid.distance = 0.5",
        "    for wr in [x for x in _items(b.wires) if x.layer == 20]:",
        "        wr.deleteMe()",
        "    b.wires.addByPath([_pt(0, 0), _pt(w, 0), _pt(w, h), _pt(0, h), _pt(0, 0)], 0, 20)",
        "    free = [n for n in names if n not in fixed]",
        "    # naive rows along the bottom edge, 4 mm pitch: a poor starting layout",
        "    per_row = max(1, int((w - 6.0) // 4.0))",
        "    k = 0",
        "    for n in names:",
        "        e = b.elements.itemByName(n)",
        "        if n in fixed:",
        "            x, y, a = fixed[n]",
        "        else:",
        "            x, y, a = 4.0 + 4.0 * (k % per_row), 3.0 + 3.0 * (k // per_row), 0",
        "            k += 1",
        "        e.x = _iu(x); e.y = _iu(y); e.angle = a",
        f"    _expect({expect_doc!r})",
        f"    ok = doc.saveAs({title!r}, folder, {description!r}, '')",
        "    _emit({'saved': bool(ok), 'elements': b.elements.count, 'signals': b.signals.count,",
        "           'airwires': b.airWires.count})",
    ])
    return bridge.run_json(body, expect_doc)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--title", required=True, help="document title; must contain 'steinmetz'")
    ap.add_argument("--project", default="tmp", help="hub project to save into (default: tmp)")
    ap.add_argument("--library", default=os.environ.get("STEINMETZ_LIBRARY", "holla"),
                    help="library with the passives, connectors and regulator "
                         "(default: $STEINMETZ_LIBRARY, else holla)")
    ap.add_argument("--circuit", default="ldo555", help="ldo555 (default) or dual555")
    args = ap.parse_args()
    if "steinmetz" not in args.title.lower():
        ap.error("--title must contain 'steinmetz' (scratch designs only)")
    spec = circuit(args.circuit, args.library)
    bridge = FusionBridge(timeout=180).connect()
    t0 = time.monotonic()

    refs = schematic.find_refs(bridge, sorted({(p[1], p[2], p[3]) for p in spec["parts"]}))
    missing = [k for k, v in refs.items() if not v]
    if missing:
        raise SystemExit(f"library components not found: {missing}")

    existing = set(bridge.run_json(
        "def run(_context):\n    _emit([d.creationId for d in _items(_app.documents)])"))

    def new_tab(kind):
        tab = bridge.document_identity()
        if (tab["type"] == "adsk::electron::" + kind and tab["creation"]
                and tab["creation"] not in existing and tab["file"] is None):
            existing.add(tab["creation"])
            return tab
        return None

    def wait_tab(label, kind):
        def capture():
            nonlocal tab
            tab = new_tab(kind)
            return tab
        tab = None
        elapsed = _wait(bridge, label, capture)
        print(f"{label:16s}{elapsed:5.2f}s")
        return tab

    _command(bridge, "NewElectronDesignDocumentCommand")
    design = wait_tab("design tab", "EcadDesignDocument")
    _command(bridge, "NewElectronSchDocumentCommand", expect_doc=design)
    schematic_tab = wait_tab("schematic tab", "SchematicDocument")

    t = time.monotonic()
    parts = [{"name": n, "ref": refs[(lib, comp, dev)], "value": val,
              "x": x * IN, "y": y * IN, "angle": ang}
             for n, lib, comp, dev, val, x, y, ang in spec["parts"]]
    r = schematic.add_parts(bridge, parts, expect_doc=schematic_tab)
    if r["failed"]:
        raise SystemExit(f"parts failed: {r['failed']}")
    schematic.add_net_class(bridge, "default", 0.25, 0.4, 0.2, expect_doc=schematic_tab)
    schematic.add_net_class(bridge, "PWR", 0.5, 0.4, 0.2, expect_doc=schematic_tab)
    c = schematic.connect(bridge, [{"name": n, "class": cls, "pins": pins}
                                   for n, cls, pins in spec["nets"]], expect_doc=schematic_tab)
    if c["failed"] or c["mismatch"] or c["open_pins"]:
        raise SystemExit(f"nets: failed {c['failed']} mismatch {c['mismatch']} "
                         f"open {c['open_pins']}")
    print(f"schematic       {time.monotonic() - t:5.2f}s  {len(r['added'])} parts, "
          f"{len(c['nets'])} nets, 0 open pins")

    _command(bridge, "SwitchPcbDocCmd", expect_doc=schematic_tab)
    board_tab = wait_tab("board tab", "BoardDocument")
    # the tab is active about a second before its elements exist
    count = "def run(_context):\n    _emit(_board().elements.count)\n"
    print(f"board elements  {_wait(bridge, 'the board elements', lambda: bridge.run_json(count, board_tab) == len(parts)):5.2f}s")

    t = time.monotonic()
    s = _board_setup(bridge, spec, args.title, args.project,
                     f"steinmetz scratch design ({args.circuit})", expect_doc=board_tab)
    print(f"outline+layout+save {time.monotonic() - t:5.2f}s  {s}")
    doc = bridge.active_document()
    print(f"active: {doc['name']} ({doc['type']}), modified {doc['modified']}")
    print(f"total {time.monotonic() - t0:.1f}s")
    return 0 if s["saved"] else 1


if __name__ == "__main__":
    sys.exit(main())
