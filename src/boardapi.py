"""Board facts that only the object API has: airwires, pours, DRC, pad geometry.

``board.read_board`` reads the board through the MCP read tool. This module
reads what that tool does not give, with one ``execute`` script per call, on
builds with the preview object API (measured on Fusion Insider 2707.1.23):

* :func:`read_live` - Fusion's own airwires (the ratsnest it draws), each
  signal's pours / routed length / hidden flag, element ``mirror`` / ``locked``
  / ``populate``, and the top and bottom copper layer numbers.
* :func:`run_drc` - ``Board.runDrc()`` and the resulting error list.
* :func:`read_pad_geometry` - every pad of every placed package, connected or
  not, from ``Element.package`` -> ``Package.smds`` / ``pads``.

All values returned are **millimetres** (the scripts convert from the object
model's internal units, 320,000 per mm). Everything here is read-only except
``run_drc``, which runs the check; it does not mark the document modified and
never loads a rules file (``runDrc(file)`` replaces the board's rules).

Facts measured on 2707.1.23 that the code relies on:

* On a native unrouted board, airwires matched the Euclidean MST over
  each net's pads (2352.71 mm both ways over 205 nets). An imported EAGLE
  board needed RATSNEST to initialize, and DRC refreshed totals after MOVE.
* ``Error.errorType`` is 1 warning, 2 error, 4 airwire - one above the
  ``ErrorTypes`` enum. DRC errors carry position and layer but no net or part
  names, so they are attributed by position (``drc.attribute``).
* Bottom copper is the layer *named* ``Bottom`` (304 on boards made by this
  build, 16 on older ones). Read it; never hard-code it.
* After ``RIPUP``, ``Signal.wires`` can still list one deleted wire
  (``isValid`` false). Count only valid wires.
* ``Board.get3dPcbDesign(False)`` crashes the script handler on a board with no
  3D PCB. Nothing here calls it.
"""
from __future__ import annotations

import re
import uuid

from bridge import FusionBridge, fusion_scratch_path

ERR_WARNING, ERR_ERROR, ERR_AIRWIRE = 1, 2, 4     # Error.errorType as returned
STATE_APPROVED = 2                                 # ErrorStates.ApprovedErrorState

# Shared Fusion-side helpers (appended after bridge.API_PRELUDE).
_HELPERS = '''
def _copper(b):
    top = bottom = None
    for l in _items(b.layers):
        if l.name == 'Top': top = l.number
        elif l.name == 'Bottom': bottom = l.number
    return {'top': top or 1, 'bottom': bottom}
def _valid_wires(s):
    return [w for w in _items(s.wires) if w.isValid]
def _airwire(a, layers):
    return {'signal': a.signal.name, 'length': _mm(a.length),
            'x1': _mm(a.startPoint.x), 'y1': _mm(a.startPoint.y),
            'x2': _mm(a.endPoint.x), 'y2': _mm(a.endPoint.y),
            'start': a.startContact.name if a.startContact else None,
            'end': a.endContact.name if a.endContact else None,
            'layers': [l for l in layers
                       if l and a.startConnectsOnLayer(l) and a.endConnectsOnLayer(l)]}
def _errors(b):
    return [{'type': e.errorType, 'state': e.state, 'code': e.code,
             'description': e.description, 'layer': e.layer,
             'x': _mm(e.x), 'y': _mm(e.y), 'signature': e.signature}
            for e in _items(b.errors)]
'''


def read_live(bridge: FusionBridge, expect_doc: str | None = None) -> dict:
    """Snapshot of the active board through the object API (read-only).

    Returns::

        {"doc": {"name", "type", "modified", "version"},
         "copper": {"top": 1, "bottom": 304},
         "checked": bool,                    # True only right after a DRC run
         "elements": {name: {"x", "y", "angle", "mirror", "locked", "populate",
                             "package"}},
         "signals": {name: {"class", "class_width", "pour_layers": [...],
                            "routed_length", "wires", "vias", "contacts",
                            "airwires", "airwires_hidden"}},
         "airwires": [{"signal", "length", "x1", "y1", "x2", "y2",
                       "start", "end", "layers": [...]}]}

    ``routed_length`` is ``Signal.totalLength``: wire lengths plus the board
    thickness per via; it excludes airwires and pours. An airwire's ``start`` /
    ``end`` are contact names (``C1.1``) or None when that end sits on a via,
    wire or pour; ``layers`` are the outer copper layers on which both ends
    connect.
    """
    body = _HELPERS + "\n".join([
        "def run(_context):",
        "    b = _board()",
        "    cu = _copper(b)",
        "    layers = [cu['top'], cu['bottom']]",
        "    els = {}",
        "    for e in _items(b.elements):",
        "        els[e.name] = {'x': _mm(e.x), 'y': _mm(e.y), 'angle': e.angle,",
        "                       'mirror': bool(e.mirror), 'locked': bool(e.locked),",
        "                       'populate': bool(e.populate), 'package': e.package.name}",
        "    sigs = {}",
        "    for s in _items(b.signals):",
        "        nc = s.netClass",
        "        sigs[s.name] = {'class': nc.name if nc else None,",
        "                        'class_width': _mm(nc.width) if nc else 0.0,",
        "                        'pour_layers': sorted(p.layer for p in _items(s.polyPours)),",
        "                        'routed_length': _mm(s.totalLength),",
        "                        'wires': len(_valid_wires(s)), 'vias': s.vias.count,",
        "                        'contacts': s.contactRefs.count,",
        "                        'airwires': s.airWires.count,",
        "                        'airwires_hidden': bool(s.airWiresHidden)}",
        "    aws = [_airwire(a, layers) for a in _items(b.airWires)]",
        "    _emit({'doc': _doc(), 'copper': cu, 'checked': bool(b.checked),",
        "           'elements': els, 'signals': sigs, 'airwires': aws})",
    ])
    return bridge.run_json(body, expect_doc)


_UNIT_MM = {"mm": 1.0, "mil": 0.0254, "mic": 0.001, "inch": 25.4}


def rule_mm(text: str | None) -> float | None:
    """A design rule length (``"6mil"``, ``"0.15mm"``) in mm, or None."""
    m = re.fullmatch(r"\s*(\d+(?:\.\d+)?)\s*(mm|mil|mic|inch)\s*", text or "")
    return float(m[1]) * _UNIT_MM[m[2]] if m else None


def _read_rules(bridge: FusionBridge, expect_doc: str | None = None) -> dict:
    """Read pad clearance and elongation settings from the board.

    The API has no design rules object, so the board is exported to the
    Fusion scratch dir, its ``<designrules>`` are read, and the file is deleted.
    The board itself is not changed.
    """
    path = fusion_scratch_path(f"steinmetz_rules_{uuid.uuid4().hex}.brd")
    body = "\n".join([
        "import os",
        "import xml.etree.ElementTree as _ET",
        "def run(_context):",
        "    b = _board()",
        "    ncs = [s.netClass for s in _items(b.signals)]",
        "    cls = max([_mm(n.clearance) for n in ncs if n] or [0.0])",
        f"    path, rules = {path!r}, {{}}",
        "    try:",
        "        os.makedirs(os.path.dirname(path), exist_ok=True)",
        "        em = b.exportManager",
        "        if em.execute(em.createEagleBrdExportOptions(path)):",
        "            for p in _ET.parse(path).findall('.//designrules/param'):",
        "                if p.get('name') in ('mdPadPad', 'psElongationLong', 'psElongationOffset'):",
        "                    rules[p.get('name')] = p.get('value')",
        "    except Exception:",
        "        rules = {}",
        "    finally:",
        "        if os.path.exists(path):",
        "            os.remove(path)",
        "    _emit(dict(rules, net_class=cls))",
    ])
    return bridge.run_json(body, expect_doc)


def read_clearance(bridge: FusionBridge, expect_doc: str | None = None) -> dict:
    """Maximum net-class and design-rule pad clearance in mm, where available."""
    r = _read_rules(bridge, expect_doc)
    cls, rule = r["net_class"] or None, rule_mm(r.get("mdPadPad"))
    return {"net_class": cls, "pad_pad": rule,
            "clearance": max([v for v in (cls, rule) if v is not None], default=None)}


def run_drc(bridge: FusionBridge, expect_doc: str | None = None,
            run: bool = True) -> dict:
    """Run ``Board.runDrc()`` (no rules file) and return the board's errors.

    ``run=False`` only reads ``Board.errors`` (airwire and most copper errors
    are live; a run adds the checks live DRC skips, such as wire stubs).
    Returns ``{"doc", "checked", "seconds", "errors": [{"type", "state",
    "code", "description", "layer", "x", "y", "signature"}]}`` with ``type``
    one of ``ERR_WARNING`` / ``ERR_ERROR`` / ``ERR_AIRWIRE``.

    Measured: 0.02-0.24 s, no dialog, the document's modified flag is
    unchanged and approved errors stay approved. It does add one undo step.
    Pours whose fill is hidden are not refilled by the check.
    """
    body = _HELPERS + "\n".join([
        "import time",
        "def run(_context):",
        "    b = _board()",
        "    t = time.time()",
        f"    if {bool(run)!r}:",
        "        if b.runDrc() is None:",
        "            raise RuntimeError('Board.runDrc() returned null (the check did not run)')",
        "    _emit({'doc': _doc(), 'checked': bool(b.checked),",
        "           'seconds': round(time.time() - t, 3), 'errors': _errors(b)})",
    ])
    return bridge.run_json(body, expect_doc)


def read_pad_geometry(bridge: FusionBridge, expect_doc: str | None = None) -> dict:
    """Pad geometry of every placed package, in package-local millimetres.

    Returns ``{element name: {"package": str, "smds": [{"name", "x", "y",
    "dx", "dy", "angle", "layer"}], "pads": [{"name", "x", "y", "diameter",
    "drill", "shape", "angle", "elongation" (percent for long/offset)}]}}``.
    Unlike the MCP ``Smd`` rows joined through ``ContactRef``,
    this covers unconnected pads and through-hole pads. A through-hole pad
    with an automatic diameter reads ``diameter`` 0.
    """
    body = "\n".join([
        "def run(_context):",
        "    b = _board()",
        "    by_pkg, out = {}, {}",
        "    for e in _items(b.elements):",
        "        p = e.package",
        "        g = by_pkg.get(p.name)",
        "        if g is None:",
        "            g = {'package': p.name,",
        "                 'smds': [{'name': s.name, 'x': _mm(s.x), 'y': _mm(s.y),",
        "                           'dx': _mm(s.dx), 'dy': _mm(s.dy), 'angle': s.angle,",
        "                           'layer': s.layer} for s in _items(p.smds)],",
        "                 'pads': [{'name': d.name, 'x': _mm(d.x), 'y': _mm(d.y),",
        "                           'diameter': _mm(d.diameter), 'drill': _mm(d.drill),",
        "                           'angle': d.angle, 'shape': {3: 'long', 4: 'offset'}.get(d.shape)}",
        "                          for d in _items(p.pads)]}",
        "            by_pkg[p.name] = g",
        "        out[e.name] = g",
        "    _emit(out)",
    ])
    geometry = bridge.run_json(body, expect_doc)
    # Pad.elongation is an alias for drill slot length. The copper extension
    # is a board rule expressed as a percentage of the pad diameter.
    elongated = [pad for g in geometry.values() for pad in g.get("pads", [])
                 if pad.get("shape") in ("long", "offset")]
    if elongated:
        rules = _read_rules(bridge, expect_doc)
        for pad in elongated:
            key = "psElongation" + pad["shape"].capitalize()
            pad["elongation"] = float(rules.get(key, 100))
    return geometry


def poured_nets(live: dict) -> set[str]:
    """Names of the signals that have at least one pour, from :func:`read_live`."""
    return {n for n, s in live["signals"].items() if s["pour_layers"]}


def hidden_nets(live: dict) -> set[str]:
    """Signals whose airwires the user has hidden in Fusion."""
    return {n for n, s in live["signals"].items() if s["airwires_hidden"]}


def airwire_total(live: dict, skip: set[str] | frozenset[str] = frozenset()) -> float:
    """Sum of Fusion's airwire lengths in mm, leaving out the signals in ``skip``."""
    return sum(a["length"] for a in live["airwires"] if a["signal"] not in skip)


def connection_counts(live: dict) -> tuple[int, int]:
    """``(total, unrouted)`` connections: a net of n contacts needs n-1."""
    total = sum(max(0, s["contacts"] - 1) for s in live["signals"].values())
    return total, len(live["airwires"])
