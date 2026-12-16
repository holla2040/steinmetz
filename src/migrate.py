"""Move a design to the library's new part names and footprints (never saves).

    steinmetz migrate                 # show what would change; changes nothing
    steinmetz migrate --apply         # do it on the open design, then check it
    steinmetz migrate --json C:\\tmp\\plan.json

Work on a **copy**. Have its schematic and board open, saved, with either tab
active. The names come from ``docs/library-migration.json``; what Fusion does
with them, and how to make a copy, is in ``docs/library-migration.md``.

Fusion's own library update matches devices by name, so a renamed or deleted
one is skipped with a small warning. ``--apply`` therefore:

1. runs the library update (``UPDATE``), which refreshes every part whose name
   did not change;
2. replaces each renamed part (``REPLACE``) on the schematic, the board follows;
3. turns the symbol, then the footprint, until pins and pads are back where
   they were. The turn is worked out from positions before and after, and has to
   agree with the angle in the map;
4. puts names and values that were moved by hand back where they were, and
   undoes values the update filled in by itself;
5. refills the copper pours and compares everything with the start.

The airwire count can't be trusted for step 3: a swapped diode still reads 0,
because its pads sit on the other net's copper. Every pad's net and position is
compared instead.

It stops at the first part that does not come out right. **Nothing is ever
saved**, and it refuses to start on a design with unsaved changes, so closing
without saving always brings the old design back.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
import time
from pathlib import Path

import boardapi
import schematic
from bridge import FusionBridge, FusionError

MAP_FILE = Path(__file__).resolve().parents[1] / "docs" / "library-migration.json"
PAD_SHIFT = 0.6    # mm a pad may move when its footprint is redrawn
PIN_SHIFT = 0.01   # mm; pins must land where the wires end
SAME = 0.001       # mm, for things that must not move at all
EXCLUDE = "Component Exclude Clearance"


class Stop(Exception):
    """The design did not come out as planned."""


# --- pure parts -------------------------------------------------------------

def load_map(path=None) -> dict:
    return json.loads(Path(path or MAP_FILE).read_text(encoding="utf-8"))


def plan(state: dict, mapping: dict) -> dict:
    """What to do with each part of ``state`` (see :func:`read_state`).

    Returns ``{"replace": [{"part", "old", "new", "angle", "symbol_angle",
    "version"}], "blocked": [(part, why)], "update": [part, ...]}``. ``old`` and
    ``new`` are ``[device set, version]``. ``angle`` is None when the map has no
    entry for the footprint. ``update`` are parts of the library that only need
    the library update.
    """
    lib = mapping["library"]
    devices = {d["old"]: d for d in mapping["devices"]}
    turns = {f["old"]: f for f in mapping["footprints"]}
    out = {"replace": [], "blocked": [], "update": []}
    for name, p in sorted(state["parts"].items()):
        if p["library"] != lib:
            continue
        d = devices.get(p["deviceset"])
        new = [d["new"], d["versions"].get(p["device"], p["device"])] if d else None
        if not d or new == [p["deviceset"], p["device"]]:
            if p["package"]:
                out["update"].append(name)
            continue
        turn = turns.get(p["package"])
        if d["status"] != "done" or (turn and turn["status"] != "done"):
            out["blocked"].append((name, "its new part is planned but not in the library yet"))
        elif len(p["instances"]) != 1:
            out["blocked"].append((name, "it has %d symbols on the schematic; only 1 is supported"
                                   % len(p["instances"])))
        else:
            out["replace"].append({
                "part": name, "old": [p["deviceset"], p["device"]], "new": new,
                "angle": turn["addAngle"] if turn else None,
                "symbol_angle": d.get("addSymbolAngle", 0),
                "version": max(d["libraryVersion"], (turn or {}).get("libraryVersion") or 0)})
    return out


def rotate(x: float, y: float, deg: float) -> tuple[float, float]:
    a = math.radians(deg)
    c, s = math.cos(a), math.sin(a)
    return x * c - y * s, x * s + y * c


def best_turn(before: dict, after: dict, origin: tuple[float, float]) -> tuple[int, float]:
    """Counterclockwise turn (0/90/180/270) that brings ``after`` onto ``before``.

    Both are ``{name: (x, y)}``; the turn is about ``origin``. Returns the turn
    and the largest distance left over. Only names in both count.
    """
    names = [n for n in before if n in after]
    if not names:
        raise Stop("no pin or pad has the same name before and after")
    best = None
    for deg in (0, 90, 180, 270):
        worst = 0.0
        for n in names:
            x, y = rotate(after[n][0] - origin[0], after[n][1] - origin[1], deg)
            worst = max(worst, math.hypot(origin[0] + x - before[n][0], origin[1] + y - before[n][1]))
        if best is None or worst < best[1] - 1e-9:
            best = (deg, worst)
    return best


def turned(angle: float, mirror: bool, deg: int) -> float:
    """Placed angle after turning by ``deg`` as seen from the top. Mirrored parts count backwards."""
    return (angle - deg if mirror else angle + deg) % 360


def orientation(angle: float, mirror: bool) -> str:
    return "%sR%g" % ("M" if mirror else "", round(angle, 3))


def compare(before: dict, after: dict, replaced: dict) -> list[str]:
    """Everything that changed and should not have. Empty means the design came out as planned.

    ``replaced`` is ``{part: [new device set, new version]}``.
    """
    bad = []
    for kind in ("parts", "elements"):
        for n in sorted(set(before[kind]) ^ set(after[kind])):
            bad.append("%s %s" % (n, "is gone" if n in before[kind] else "is new"))
    for n, p in before["parts"].items():
        q = after["parts"].get(n)
        if not q:
            continue
        want = replaced.get(n, [p["deviceset"], p["device"]])
        if [q["deviceset"], q["device"]] != want:
            bad.append("%s is %s%s, expected %s%s" % (n, q["deviceset"], q["device"], *want))
        if q["value"] != p["value"]:
            bad.append("%s has value %r, it was %r" % (n, q["value"], p["value"]))
        for i, j in zip(p["instances"], q["instances"]):
            # a drawing frame shows when the file was last saved, and that changes by itself
            for a, v in i["attributes"].items() if p["package"] else ():
                if j["attributes"].get(a) != v:
                    bad.append("%s attribute %s is %r, it was %r" % (n, a, j["attributes"].get(a), v))
            for pin, (x, y, net) in i["pins"].items():
                got = j["pins"].get(pin)
                if not got:
                    bad.append("%s has no pin %s now" % (n, pin))
                elif got[2] != net:
                    bad.append("%s pin %s is on net %s, it was on %s" % (n, pin, got[2], net))
                elif math.hypot(got[0] - x, got[1] - y) > PIN_SHIFT:
                    bad.append("%s pin %s moved away from its wire" % (n, pin))
    for n, e in before["elements"].items():
        f = after["elements"].get(n)
        if not f:
            continue
        if math.hypot(e["x"] - f["x"], e["y"] - f["y"]) > SAME or e["mirror"] != f["mirror"]:
            bad.append("%s moved or changed side" % n)
        if n not in replaced and abs((e["angle"] - f["angle"] + 180) % 360 - 180) > 0.01:
            bad.append("%s turned from %g to %g" % (n, e["angle"], f["angle"]))
        for pad, (x, y, net) in e["pads"].items():
            got = f["pads"].get(pad)
            if not got or got[2] != net:
                bad.append("%s pad %s is on net %s, it was on %s" % (n, pad, got and got[2], net))
            elif math.hypot(got[0] - x, got[1] - y) > PAD_SHIFT:
                bad.append("%s pad %s moved %.2f mm" % (n, pad, math.hypot(got[0] - x, got[1] - y)))
    for k in ("wires", "vias"):
        if before[k] != after[k]:
            bad.append("the board has %d %s, it had %d" % (after[k], k, before[k]))
    if after["airwires"] > before["airwires"]:
        bad.append("%d airwires, there were %d" % (after["airwires"], before["airwires"]))
    return bad


# --- Fusion -----------------------------------------------------------------

_FIND = '''
def _pair():
    p = _app.activeProduct
    s, b = _E.Schematic.cast(p), _E.Board.cast(p)
    if s: b = s.linkedBoard
    elif b: s = b.linkedSchematic
    if not s or not b:
        raise RuntimeError('open the schematic and the board of one design, and make one of them the active tab')
    return s, b
def _documents():
    # a linked schematic can't be asked for its document (InternalValidationError), the design project knows both
    mine = _app.activeDocument.dataFile.id if _app.activeDocument.isSaved else None
    docs = [d for d in _app.documents if d.isSaved]
    for q in docs:
        if not q.objectType.endswith('EcadDesignDocument'): continue
        ids = [f.id for f in _items(q.dataFile.childReferences)]
        if mine not in ids: continue
        o = {}
        for d in docs:
            k = {'SchematicDocument': 'schematic', 'BoardDocument': 'board'}.get(d.objectType.split('::')[-1])
            if k and d.dataFile.id in ids:
                f = d.dataFile
                o[k] = {'name': d.name, 'creation': d.creationId, 'modified': bool(d.isModified),
                        'folder': f.parentProject.name + '/' + f.parentFolder.name}
        if len(o) == 2: return o
    raise RuntimeError('open the saved design project, its schematic and its board, and make one of the last two the active tab')
def _texts(o):
    return {a.name: [_mm(a.text.x), _mm(a.text.y), a.text.angle] for a in _items(o.attributes)
            if a.name in ('NAME', 'VALUE') and a.text} if o.smashed else {}
'''


def read_state(bridge: FusionBridge) -> dict:
    """Parts, pins, placed footprints, pads and nets of the open design. Read-only, either tab."""
    return bridge.run_json(_FIND + '''
def run(_context):
    s, b = _pair(); parts = {}; els = {}
    for p in _items(s.parts):
        ds, d = p.deviceset, p.device
        ins = []
        for i in _items(p.instances):
            ins.append({'sheet': i.sheet, 'x': _mm(i.x), 'y': _mm(i.y), 'angle': i.angle, 'mirror': bool(i.mirror),
                        'texts': _texts(i),
                        'attributes': {a.name: a.value for a in _items(i.attributes) if a.name not in ('NAME', 'VALUE')},
                        'pins': {q.name: [_mm(q.pin.x), _mm(q.pin.y), q.net.name if q.net else None]
                                 for q in _items(i.pins)}})
        parts[p.name] = {'library': ds.library if isinstance(getattr(ds, 'library', None), str) else None,
                         'deviceset': ds.name if ds else None, 'device': d.name if d else None,
                         'package': d.package.name if d and d.package else None,
                         'value': p.value, 'instances': ins}
    libs = [l.name for l in _items(s.libraries)]
    for p in parts.values():
        if p['library'] is None and len(libs) == 1:
            p['library'] = libs[0]
    for e in _items(b.elements):
        els[e.name] = {'x': _mm(e.x), 'y': _mm(e.y), 'angle': e.angle, 'mirror': bool(e.mirror),
                       'package': e.package.name, 'texts': _texts(e), 'pads': {}}
    for g in _items(b.signals):
        for c in _items(g.contactRefs):
            els[c.element.name]['pads'][c.contact.name] = [_mm(c.center.x), _mm(c.center.y), g.name]
    _emit({'parts': parts, 'elements': els,
           'libraries': {l.name: l.id for l in _items(s.libraries)},
           'wires': sum(g.wires.count for g in _items(b.signals)), 'vias': b.vias.count,
           'airwires': b.airWires.count})
''')


def read_documents(bridge: FusionBridge) -> dict:
    """``{"schematic" | "board": {"name", "creation", "modified", "folder"}}`` of the open design."""
    return bridge.run_json(_FIND + "def run(_context):\n    _emit(_documents())\n")


def library_version(bridge: FusionBridge, lib_id: str) -> int | None:
    """Version of the library file in the hub, or None if it can't be found."""
    return bridge.run_json('''
def run(_context):
    f = None
    try:
        f = _app.data.findFileById('urn:adsk.wipprod:dm.lineage:' + %r.rsplit('vf.', 1)[-1])
    except Exception:
        pass
    _emit(f.latestVersionNumber if f else None)
''' % lib_id)


class Design:
    """The open design: switches tabs and runs commands, always on the same two documents."""

    def __init__(self, bridge: FusionBridge, docs: dict):
        self.bridge = bridge
        self.tabs = {k: docs[k]["creation"] for k in ("schematic", "board")}
        self.active = None

    def show(self, which: str) -> dict:
        if self.active != which:
            self.bridge.run_json('''
def run(_context):
    for d in _app.documents:
        if d.creationId == %r:
            d.activate()
    _emit(True)
''' % self.tabs[which])
            for _ in range(40):
                time.sleep(0.25)
                if self.bridge.document_identity()["creation"] == self.tabs[which]:
                    break
            else:
                raise Stop("could not switch to the %s tab" % which)
            self.active = which
        return self.bridge.document_identity()

    def run(self, which: str, *commands: str) -> list[str]:
        doc = self.show(which)
        r = self.bridge.execute_commands(list(commands), stop_on_error=True, expect_doc=doc)
        bad = [x for x in r["results"] if x["status"] > 1]
        if bad:
            raise Stop("%s: %s" % (bad[0]["command"], " ".join(bad[0]["messages"]) or "refused"))
        return [m for x in r["results"] for m in x["messages"]]

    def fill_pours(self) -> None:
        doc = self.show("board")
        self.bridge.run_json('''
def run(_context):
    for s in _items(_board().signals):
        for p in _items(s.polyPours):
            p.fillVisible = True
    _emit(True)
''', doc)
        time.sleep(1)

    def put_back_texts(self, which: str, texts: dict) -> None:
        """``{part: {"NAME": [x, y, angle], ...}}`` of names and values moved by hand."""
        doc = self.show(which)
        self.bridge.run_json('''
def run(_context):
    want = %r
    if %r == 'board':
        objs = {e.name: e for e in _items(_board().elements)}
    else:
        objs = {p.name: p.instances.item(0) for p in _items(_schematic().parts) if p.name in want}
    for n, t in want.items():
        for a in _items(objs[n].attributes):
            if a.name in t and a.text:
                a.text.angle = t[a.name][2]
                a.text.x = _iu(t[a.name][0]); a.text.y = _iu(t[a.name][1])
    _emit(True)
''' % (texts, which), doc)

    def set_values(self, values: dict) -> None:
        doc = self.show("schematic")
        self.bridge.run_json('''
def run(_context):
    want = %r
    for p in _items(_schematic().parts):
        if p.name in want:
            p.value = want[p.name]
    _emit(True)
''' % values, doc)


def errors(bridge: FusionBridge) -> dict:
    """``{description: count}`` of DRC errors and warnings, airwires left out."""
    out = {}
    for e in boardapi.run_drc(bridge)["errors"]:
        if e["type"] != boardapi.ERR_AIRWIRE:
            out[e["description"]] = out.get(e["description"], 0) + 1
    return out


def apply(bridge: FusionBridge, docs: dict, before: dict, todo: dict, library: str, say=print) -> dict:
    """Do the plan. Returns ``{"drc_before", "drc_after", "missing", "problems"}``.

    ``missing`` is Fusion's text about devices that are in neither the library nor the map. Never saves.
    """
    d = Design(bridge, docs)
    d.fill_pours()
    before = read_state(bridge)
    drc0 = errors(bridge)
    say("updating the library")
    d.run("schematic", "UPDATE '%s';" % library)
    for r in todo["replace"]:
        n = r["part"]
        d.run("schematic", "REPLACE %s '%s%s@%s';" % (n, *r["new"], library))
        was = before["parts"][n]["instances"][0]
        now = read_state(bridge)["parts"][n]["instances"][0]
        xy = lambda i: {k: v[:2] for k, v in i["pins"].items()}
        deg, off = best_turn(xy(was), xy(now), (now["x"], now["y"]))
        if off > PIN_SHIFT:
            raise Stop("%s: no turn puts the new symbol's pins back on the wires (%.2f mm off)" % (n, off))
        if deg != r["symbol_angle"] % 360:
            raise Stop("%s: the symbol needs %d degrees, the map says %d" % (n, deg, r["symbol_angle"]))
        if deg:
            d.run("schematic", "EDIT .s%d;" % now["sheet"],
                  "ROTATE =%s '%s';" % (orientation(turned(now["angle"], now["mirror"], deg), now["mirror"]), n))
        say("%s: %s%s -> %s%s%s" % (n, *r["old"], *r["new"], ", symbol turned %d" % deg if deg else ""))
    for r in todo["replace"]:
        n = r["part"]
        was, now = before["elements"][n], read_state(bridge)["elements"][n]
        if not was["pads"]:
            raise Stop("%s: no pad is connected, so its turn can't be checked" % n)
        xy = lambda e: {k: v[:2] for k, v in e["pads"].items()}
        deg, off = best_turn(xy(was), xy(now), (now["x"], now["y"]))
        if off > PAD_SHIFT:
            raise Stop("%s: no turn puts the new pads back (%.2f mm off)" % (n, off))
        if deg != (r["angle"] or 0) % 360:
            raise Stop("%s: the footprint needs %d degrees, the map says %s" % (n, deg, r["angle"]))
        if deg:
            d.run("board", "ROTATE =%s '%s';"
                  % (orientation(turned(now["angle"], now["mirror"], deg), now["mirror"]), n))
        say("%s: %s, turned %d, pads within %.2f mm" % (n, now["package"], deg, off))
    missing = [m for m in d.run("schematic", "UPDATE '%s';" % library) if "not been found" in m]
    names = [r["part"] for r in todo["replace"]]
    for which, kind in (("board", "elements"), ("schematic", "parts")):
        get = (lambda n: before["elements"][n]["texts"]) if kind == "elements" else \
              (lambda n: before["parts"][n]["instances"][0]["texts"])
        texts = {n: get(n) for n in names if get(n)}
        if texts:
            d.put_back_texts(which, texts)
    now = read_state(bridge)
    values = {n: p["value"] for n, p in before["parts"].items()
              if n in now["parts"] and now["parts"][n]["value"] != p["value"]}
    if values:
        d.set_values(values)
        say("value put back as it was: " + ", ".join(sorted(values)))
    d.fill_pours()
    after = read_state(bridge)
    return {"drc_before": drc0, "drc_after": errors(bridge), "missing": missing,
            "problems": compare(before, after, {r["part"]: r["new"] for r in todo["replace"]})}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--apply", action="store_true", help="do it; without this only the plan is shown")
    ap.add_argument("--map", default=None, metavar="FILE", help="default: docs/library-migration.json")
    ap.add_argument("--json", default=None, metavar="PATH", help="write the plan and result here")
    a = ap.parse_args()
    mapping = load_map(a.map)
    lib = mapping["library"]
    bridge = FusionBridge(timeout=120).connect()
    try:
        docs = read_documents(bridge)
        state = read_state(bridge)
    except FusionError as ex:
        print("migrate: %s" % str(ex).strip().splitlines()[-1], file=sys.stderr)
        return 2
    todo = plan(state, mapping)
    print("design   %s  (%s)" % (docs["board"]["name"], docs["board"]["folder"]))
    for r in todo["replace"]:
        print("replace  %-6s %s%s -> %s%s, turn %s" % (r["part"], *r["old"], *r["new"], r["angle"] or 0))
    for n, why in todo["blocked"]:
        print("BLOCKED  %-6s %s" % (n, why))
    print("update   %d other parts from %s get their current footprint" % (len(todo["update"]), lib))

    stop = []
    if lib not in state["libraries"]:
        stop.append("the design does not use the library %s" % lib)
    else:
        have = library_version(bridge, state["libraries"][lib])
        need = max([r["version"] for r in todo["replace"]] or [0])
        if have is None:
            print("note     the library file was not found, so its version is not checked")
        elif have < need:
            stop.append("%s is version %d in the hub, the map needs %d" % (lib, have, need))
    if todo["blocked"]:
        stop.append("some parts are blocked")
    refs = schematic.find_refs(bridge, sorted({(lib, *r["new"]) for r in todo["replace"]})) if todo["replace"] else {}
    stop += ["%s%s is not in the library" % k[1:] for k, v in refs.items() if not v]
    for k in ("schematic", "board"):
        if docs[k]["modified"]:
            stop.append("the %s has unsaved changes; save or close it first" % k)
    for s in stop:
        print("STOP     " + s)
    result = None
    code = 1 if stop else 0
    if a.apply and not stop:
        print()
        try:
            result = apply(bridge, docs, state, todo, lib)
            for k in sorted(set(result["drc_before"]) | set(result["drc_after"])):
                x, y = result["drc_before"].get(k, 0), result["drc_after"].get(k, 0)
                print("DRC      %-32s %d -> %d" % (k, x, y))
            if result["drc_after"].get(EXCLUDE, 0) > result["drc_before"].get(EXCLUDE, 0):
                print("note     %s: the new footprints have keepouts the old ones lacked." % EXCLUDE)
                print("         Nothing moved, so these are places where parts were already close together.")
            for m in result["missing"]:
                print("note     " + " ".join(m.split()))
            for p in result["problems"]:
                print("PROBLEM  " + p)
            code = 1 if result["problems"] else 0
        except (Stop, FusionError) as ex:
            print("STOPPED  %s" % ex)
            result, code = {"stopped": str(ex)}, 1
        print("\n" + ("Not right: close the schematic, board and design without saving."
                      if code else "Done: every pad and pin is on its old net. Not saved: look at it, then save it yourself."))
    elif not stop:
        print("\nNothing was changed. Work on a copy, then run it again with --apply.")
    if a.json:
        Path(a.json).write_text(json.dumps({"plan": todo, "stop": stop, "result": result}, indent=1), encoding="utf-8")
    return code


if __name__ == "__main__":
    sys.exit(main())
