"""A tiny in-memory stand-in for the parts of ``adsk.electron`` that the
Fusion-side routing script uses, so its keep / roll-back logic runs in tests.

Model: a board with signals, airwires between points, and *obstacles* (points).
A routed wire that passes within ``OBSTACLE_R`` of an obstacle is a DRC
"Overlap" error at that obstacle. ``RIPUP (x y);`` removes the wire under the
point and un-fills every pour, as Fusion does. Coordinates are internal units.
"""
from __future__ import annotations

import math
import re
import types

IU = 320000
OBSTACLE_R = 0.2 * IU


class Coll:
    def __init__(self, items):
        self._items = items

    @property
    def count(self):
        return len(self._live())

    def _live(self):
        return self._items() if callable(self._items) else self._items

    def item(self, i):
        return self._live()[i]

    def itemByName(self, name):
        return next((x for x in self._live() if x.name == name), None)


class Pt:
    def __init__(self, x, y):
        self.x, self.y = int(x), int(y)


class Wire:
    def __init__(self, a, b, width):
        self.startPoint, self.endPoint, self.width = Pt(*a), Pt(*b), width
        self.isValid = True

    @property
    def length(self):
        return int(round(math.hypot(self.endPoint.x - self.startPoint.x,
                                    self.endPoint.y - self.startPoint.y)))


class AirWire:
    def __init__(self, signal, a, b):
        self.signal, self.startPoint, self.endPoint = signal, Pt(*a), Pt(*b)
        self.isValid = True


class Pour:
    def __init__(self):
        self.fillVisible = True


class Via:
    def __init__(self, signal, at):
        self.signal, self.center, self.isValid = signal, Pt(*at), True

    def deleteMe(self):
        self.signal._vias.remove(self)
        self.isValid = False
        return True


class RouteInput:
    def __init__(self, start, layer, width):
        self.points, self.layer, self.width = [(start.x, start.y, layer)], layer, width
        self.via_at = []

    def lineTo(self, pt):
        self.points.append((pt.x, pt.y, self.layer))
        return self

    def changeLayer(self, layer, drill=0, diameter=0):
        self.via_at.append(self.points[-1][:2])
        self.layer = layer
        self.points.append(self.points[-1][:2] + (layer,))
        return self


class Routing:
    def __init__(self, signal):
        self.signal = signal

    def createInput(self, start, layer, width=0):
        return RouteInput(start, layer, width)

    def route(self, ri):
        s, board = self.signal, self.signal.board
        if any(l in board.refuse_layers for _, _, l in ri.points):
            raise RuntimeError("3 : layer is not a copper layer of this board")
        rid = ("path", len(board.route_calls))
        new = []
        for p, q in zip(ri.points, ri.points[1:]):
            if p[:2] != q[:2]:
                w = Wire(p[:2], q[:2], ri.width or s.class_width)
                w.route, w.layer = rid, p[2]
                new.append(w)
        vias = [Via(s, at) for at in ri.via_at]
        s._wires += new
        s._vias += vias
        board.route_calls.append((s.name, "path"))
        return types.SimpleNamespace(wires=Coll(new), vias=Coll(vias))

    def routeAirWires(self, airwires, layer, width, style):
        s, board = self.signal, self.signal.board
        aw = airwires[0]
        if not aw.isValid:
            raise RuntimeError("3 : air wire is no longer valid")
        if layer in board.refuse_layers:
            raise RuntimeError("3 : layer %d is not a copper layer of this board" % layer)
        a, b = (aw.startPoint.x, aw.startPoint.y), (aw.endPoint.x, aw.endPoint.y)
        if style == 0:
            path = [a, b]
        elif style == 1:                       # horizontal then vertical
            path = [a, (b[0], a[1]), b]
        elif style == 2:                       # vertical then horizontal
            path = [a, (a[0], b[1]), b]
        else:
            path = [a, b]
        new = [Wire(p, q, width or s.class_width) for p, q in zip(path, path[1:]) if p != q]
        for w in new:
            w.route = (a, b, len(board.route_calls))     # which airwire it replaced
        s._wires += new
        aw.isValid = False
        s._airwires.remove(aw)
        board.route_calls.append((s.name, style))
        return types.SimpleNamespace(wires=Coll(new), vias=Coll([]))


class Signal:
    def __init__(self, board, name, class_width=80000):
        self.board, self.name, self.class_width = board, name, class_width
        self._wires, self._airwires, self._pours, self._vias = [], [], [], []
        self.vias = Coll(lambda: self._vias)
        self.wires = Coll(lambda: self._wires)
        self.airWires = Coll(lambda: self._airwires)
        self.polyPours = Coll(lambda: self._pours)
        self.routing = Routing(self)

    @property
    def totalLength(self):
        return sum(w.length for w in self._wires)


def _dist(p, a, b):
    ax, ay, bx, by = a.x, a.y, b.x, b.y
    dx, dy = bx - ax, by - ay
    if dx == 0 and dy == 0:
        return math.hypot(p[0] - ax, p[1] - ay)
    t = max(0.0, min(1.0, ((p[0] - ax) * dx + (p[1] - ay) * dy) / float(dx * dx + dy * dy)))
    return math.hypot(p[0] - (ax + t * dx), p[1] - (ay + t * dy))


class Board:
    def __init__(self):
        self._signals, self.obstacles, self.preexisting = [], [], []
        self.signals = Coll(lambda: self._signals)
        self.errors = Coll(lambda: self._errors())
        self.airWires = Coll(lambda: [a for s in self._signals for a in s._airwires])
        self.drc_runs, self.commands, self.route_calls = 0, [], []
        self.layers = Coll([types.SimpleNamespace(name="Top", number=1),
                            types.SimpleNamespace(name="Route16", number=16),
                            types.SimpleNamespace(name="Bottom", number=304)])
        self.refuse_layers, self.ripup_works = set(), True

    def add_signal(self, name, airwires, pour=False):
        s = Signal(self, name)
        for a, b in airwires:
            s._airwires.append(AirWire(s, (a[0] * IU, a[1] * IU), (b[0] * IU, b[1] * IU)))
        if pour:
            s._pours.append(Pour())
        self._signals.append(s)
        return s

    def _errors(self):
        out = [types.SimpleNamespace(errorType=2, state=st, code=5, layer=1,
                                     x=int(x * IU), y=int(y * IU), description="Clearance")
               for x, y, st in self.preexisting]
        for ox, oy in self.obstacles:
            p = (ox * IU, oy * IU)
            for s in self._signals:
                for w in s._wires:
                    if _dist(p, w.startPoint, w.endPoint) <= OBSTACLE_R:
                        out.append(types.SimpleNamespace(
                            errorType=2, state=0, code=19, layer=1, x=int(p[0]), y=int(p[1]),
                            description="Overlap"))
        out += [types.SimpleNamespace(errorType=4, state=0, code=21, layer=19, x=0, y=0,
                                      description="Airwire") for _ in self.airWires._live()]
        return out

    def runDrc(self):
        self.drc_runs += 1
        return self.errors

    def createCommandInput(self):
        return types.SimpleNamespace(cmds=[], add=None, stopOnError=False,
                                     rollbackOnError=False)

    def executeCommands(self, ci):
        raise NotImplementedError


def install(board: Board) -> dict:
    """``sys.modules`` entries (adsk, adsk.core, adsk.electron) backed by ``board``."""
    adsk = types.ModuleType("adsk")
    core = types.ModuleType("adsk.core")
    electron = types.ModuleType("adsk.electron")
    doc = types.SimpleNamespace(name="steinmetz-fake", isModified=True,
                                objectType="adsk::electron::BoardDocument")
    app = types.SimpleNamespace(activeDocument=doc, activeProduct=board, version="fake")
    core.Application = types.SimpleNamespace(get=lambda: app)
    electron.Board = types.SimpleNamespace(cast=lambda p: p)
    electron.EcadPoint2D = types.SimpleNamespace(create=lambda x, y: Pt(x, y))

    class CI:
        def __init__(self):
            self.cmds, self.stopOnError, self.rollbackOnError = [], False, False

        def add(self, c):
            self.cmds.append(c)

    def execute(ci):
        results = []
        for c in ci.cmds:
            board.commands.append(c)
            m = re.match(r"RIPUP \(([-\d.]+)mm ([-\d.]+)mm\);", c)
            if m and board.ripup_works:
                p = (float(m.group(1)) * IU, float(m.group(2)) * IU)
                for s in board._signals:
                    for w in list(s._wires):
                        if _dist(p, w.startPoint, w.endPoint) <= 16:
                            s._wires.remove(w)
                            w.isValid = False
                            # once the whole route is gone it is an airwire again
                            if w.route[0] != "path" and                                     not any(o.route == w.route for o in s._wires):
                                s._airwires.append(AirWire(s, w.route[0], w.route[1]))
                            break
                for s in board._signals:
                    for pour in s._pours:
                        pour.fillVisible = False
            results.append(types.SimpleNamespace(command=c, status=0, messages=[]))
        return types.SimpleNamespace(commandResults=results)

    board.createCommandInput = CI
    board.executeCommands = execute
    adsk.core, adsk.electron = core, electron
    adsk.doEvents = lambda: None
    return {"adsk": adsk, "adsk.core": core, "adsk.electron": electron}
