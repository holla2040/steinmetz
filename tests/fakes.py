"""Test doubles: a bridge that never touches Fusion, and small synthetic boards."""
from __future__ import annotations

import json
import sys
import types
from pathlib import Path

SRC = Path(__file__).resolve().parents[1] / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

import bridge as bridge_mod                      # noqa: E402
from board import Board, ContactBox, Element, Pad  # noqa: E402


class FakeBridge(bridge_mod.FusionBridge):
    """``FusionBridge`` with ``execute`` and ``electronics_read`` stubbed.

    ``replies`` are consumed in order by ``execute``: a dict/list is wrapped
    in the ``run_json`` markers, a string is returned as the raw message, an
    exception instance is raised. Every script is compiled first, so a syntax
    error in generated Fusion-side code fails the test.
    """

    def __init__(self, replies=None, rows=None):
        self.scripts: list[str] = []
        self.replies = list(replies or [])
        self.rows = rows or {}
        self._command_api = True

    def connect(self):
        return self

    def _board_readable(self) -> bool:
        return True          # the board editor is active, so ensure_board is a no-op

    def execute(self, python_source: str) -> dict:
        compile(python_source, "<fusion script>", "exec")
        self.scripts.append(python_source)
        reply = self.replies.pop(0) if self.replies else {}
        if isinstance(reply, Exception):
            raise reply
        if not isinstance(reply, str):
            reply = bridge_mod._JSON_START + json.dumps(reply) + bridge_mod._JSON_END
        return {"success": True, "message": reply}

    def electronics_read(self, entity_type, fields=None, filters=None, page=1000, *, mm_fields=()):
        return list(self.rows.get(entity_type, []))


def fake_adsk():
    """Minimal ``adsk`` package so Fusion-side preludes can be exec'd in tests."""
    adsk = types.ModuleType("adsk")
    core = types.ModuleType("adsk.core")
    electron = types.ModuleType("adsk.electron")

    class _Doc:
        name = "steinmetz-test"
        objectType = "adsk::electron::BoardDocument"
        isModified = False

    class _App:
        activeDocument = _Doc()
        activeProduct = None
        version = "test"

    class Application:
        @staticmethod
        def get():
            return _App()

    core.Application = Application
    adsk.core, adsk.electron = core, electron
    adsk.doEvents = lambda: None
    return {"adsk": adsk, "adsk.core": core, "adsk.electron": electron}


def make_board() -> Board:
    """U1 (4 pads) with R1, R2 and C1 around it; nets A, B, GND (3 pins), EN."""
    els = {
        1: Element(1, "U1", 10.0, 10.0, 0.0, 100),
        2: Element(2, "R1", 5.0, 10.0, 0.0, 200),
        3: Element(3, "R2", 15.0, 10.0, 0.0, 200),
        4: Element(4, "C1", 10.0, 4.0, 0.0, 200),
    }
    signals = {11: "A", 12: "B", 13: "GND", 14: "EN"}
    pads = [
        Pad(1, 11, 9.0, 10.0), Pad(2, 11, 5.5, 10.0),      # A: U1 - R1
        Pad(1, 12, 11.0, 10.0), Pad(3, 12, 14.5, 10.0),    # B: U1 - R2
        Pad(1, 13, 10.0, 9.0), Pad(4, 13, 10.0, 4.5), Pad(2, 13, 4.5, 10.0),  # GND
        Pad(3, 14, 15.5, 10.0), Pad(4, 14, 10.0, 3.5),     # EN: R2 - C1
    ]
    box = [ContactBox(-0.8, -0.4, 0.8, 0.4)]
    contact_boxes = {1: [ContactBox(-1.5, -1.5, 1.5, 1.5)], 2: box, 3: box, 4: box}
    packages = {100: {"name": "QFN", "x1": -2, "y1": -2, "x2": 2, "y2": 2},
                200: {"name": "0603", "x1": -1, "y1": -0.5, "x2": 1, "y2": 0.5}}
    return Board(elements=els, packages=packages, signals=signals, pads=pads,
                 contact_boxes=contact_boxes, exclude_boxes={},
                 outline=(0.0, 0.0, 20.0, 20.0))


def make_live(board: Board | None = None, **over) -> dict:
    """A ``boardapi.read_live`` result consistent with :func:`make_board`."""
    def sig(contacts, **kw):
        d = {"class": "default", "class_width": 0.25, "pour_layers": [],
             "routed_length": 0.0, "wires": 0, "vias": 0, "contacts": contacts,
             "airwires": contacts - 1, "airwires_hidden": False}
        d.update(kw)
        return d

    def aw(signal, x1, y1, x2, y2, start, end, layers=(1,)):
        length = ((x1 - x2) ** 2 + (y1 - y2) ** 2) ** 0.5
        return {"signal": signal, "length": round(length, 6), "x1": x1, "y1": y1,
                "x2": x2, "y2": y2, "start": start, "end": end, "layers": list(layers)}

    live = {
        "doc": {"name": "steinmetz-test", "type": "BoardDocument", "modified": False,
                "version": "test"},
        "copper": {"top": 1, "bottom": 304}, "checked": False,
        "elements": {n: {"x": 0, "y": 0, "angle": 0, "mirror": False, "locked": False,
                         "populate": True, "package": "P"}
                     for n in ("U1", "R1", "R2", "C1")},
        "signals": {"A": sig(2), "B": sig(2), "GND": sig(3), "EN": sig(2)},
        "airwires": [
            aw("A", 9.0, 10.0, 5.5, 10.0, "U1.1", "R1.2"),
            aw("B", 11.0, 10.0, 14.5, 10.0, "U1.2", "R2.1"),
            aw("GND", 10.0, 9.0, 10.0, 4.5, "U1.3", "C1.1"),
            aw("GND", 10.0, 9.0, 4.5, 10.0, "U1.3", "R1.1"),
            aw("EN", 15.5, 10.0, 10.0, 3.5, "R2.2", "C1.2"),
        ],
    }
    live.update(over)
    return live


def err(kind=2, code=19, desc="Overlap", layer=1, x=0.0, y=0.0, state=0):
    return {"type": kind, "state": state, "code": code, "description": desc,
            "layer": layer, "x": x, "y": y, "signature": ""}
