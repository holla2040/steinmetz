"""Minimal-airwire placement of the *selected* parts on a live Fusion board.

Steinmetz's first tool. It optimizes only the components you've selected in
Fusion and freezes everything else. **Select nothing and it does nothing.**

The placement problem for passives around an IC is *separable*: a 2-port R/C
straddles two pads on the (fixed) IC and shares no net with the other movable
parts, so its airwire depends only on its own position and rotation — the parts
interact only by not overlapping. So the placer works per-part:

1. **Optimal-region seed** (:meth:`Placer.place`): each selected part is dropped
   at the ``(rotation, position)`` that minimizes *its own* ratsnest — an outward
   ring search from where its connections want its origin, swept over rotations,
   legalized against the frozen anchors and the parts already placed. This lands
   each part in the legal crescent just outside the IC with its pads pointing back
   at the balls they connect to.
2. **Quench** (:meth:`Placer.improve`): a zero-temperature greedy pass —
   nudge / rotate / same-footprint swap, accepting only strict cost improvements —
   that resolves the one real coupling (two parts wanting the same spot).

The selection is read over the bridge (see ``src/selection.py``): GROUP-select
the parts in the Board editor (the rubber-band Group tool) and they're captured
automatically. ``--only`` bypasses that with an explicit ref list.

By default, airwire length and a small crossing penalty guide placement.
Use --strategy affinity with --pair C1=U1 for explicit pin proximity,
congestion for crowded signal corridors or escape for pad obstructions.
Each adds refinement after the airwire solution. Alternatively use --strategy
anneal to search from the current board with temporary overlaps in memory.
Annealing scores airwires, pairs and overlap only. Use --dry-run to preview.

Optional halo and edge-margin terms are **off by default**. Rotation
is chosen jointly with position in ``--rotate`` steps (default 90° => 0/90/180/270;
``--rotate 1`` = free 1°). Placed origins snap to one tenth of Fusion's current
main grid by default; use ``--grid`` for the full main grid or ``--nogrid`` to
disable snapping. The grid value is queried from Fusion on every run. Because
rotation depends on
the EAGLE angle convention, after writing the ``ROTATE``/``MOVE``s (each
terminated with ``;``) the tool re-reads the board and checks the **actual pad
positions** of every moved part against its prediction — the gate that proves the
transform matched Fusion. Changes are unsaved until you save in Fusion.

    python src/place.py                 # place the current selection (90° steps)
    python src/place.py --strategy escape --dry-run
    python src/place.py --strategy congestion --dry-run
    python src/place.py --strategy affinity --only C1 --pair C1=U1 --dry-run
    python src/place.py --rotate 1      # let parts rotate freely, in 1° steps
    python src/place.py --only R4 R5 R8 # override the selection with these refs
    python src/place.py --refine-only   # quench the current layout, no re-seed
    python src/place.py --grid          # snap origins to Fusion's main grid
    python src/place.py --nogrid        # disable origin snapping
    python src/place.py --ignore-nets GND "VCC*"
    python src/place.py --include-nets VCC VSS  # count these power nets too

Run with a board open in Fusion.
"""
from __future__ import annotations

import argparse
import fnmatch
import math
import re
import time

import boardapi
import drc as drc_mod
import anneal
import strategies
from board import Board, ContactBox, read_board
from bridge import (CMD_FAILED, CMD_NOT_EXECUTED, FusionBridge, FusionError,
                    fusion_scratch_path)
from placevec import VecEngine
from selection import read_selection

# Nets excluded from the airwire objective by default (plane-routed power).
_POWER = re.compile(r"^(GND|AGND|DGND|VSS|VDD|VCC|VEE|VBAT|VREF|VTT|[+]?\d+V\d*|"
                    r"3V3|1V1|2V5|5V|1V2|1V8)\d*$", re.I)


# Gap between parts when the board's own clearance can't be read.
_FALLBACK_CLEARANCE = 0.1


def is_power(name: str, pin_count: int, extra: list[str],
             poured: set[str] | None = None,
             include: list[str] | None = None) -> bool:
    """True when a net is left out of the airwire objective (plane-routed).

    ``extra`` (``--ignore-nets`` patterns) always wins; after that ``include``
    (``--include-nets`` patterns) makes a net count. ``poured`` is the set
    of net names that have a copper pour on the board (``Signal.polyPours``,
    read by ``boardapi.read_live``):

    * **The board has pours** (``poured`` non-empty): a net is a plane net if
      it has a pour, or if its name looks like a supply (its pour may not be
      drawn yet). Fan-out alone no longer counts - a 12-pin enable line with
      no pour is a signal and is optimized.
    * **No pour information** (``None``: older build, or the read failed) or
      **no pours drawn yet** (empty set): the old guess - supply-like name, or
      8 or more pins.
    """
    if any(fnmatch.fnmatch(name, p) for p in extra):
        return True
    if any(fnmatch.fnmatch(name, p) for p in include or ()):
        return False
    if poured:
        return name in poured or bool(_POWER.match(name))
    if _POWER.match(name):
        return True
    return pin_count >= 8          # large fan-out => plane-like


def format_elapsed(seconds: float) -> str:
    if seconds < 60:
        return f"{seconds:5.1f}s"
    minutes, secs = divmod(seconds, 60)
    return f"{int(minutes):2d}m{secs:04.1f}s"


class Progress:
    """Throttled elapsed-time progress lines for long placement searches."""

    def __init__(self, start: float | None = None, interval: float = 10.0):
        self.start = start if start is not None else time.monotonic()
        self.interval = interval
        self.last = 0.0

    def elapsed(self) -> float:
        return time.monotonic() - self.start

    def log(self, message: str) -> None:
        now = time.monotonic()
        self.last = now
        print(f"[{format_elapsed(now - self.start)}] {message}", flush=True)

    def tick(self, message: str) -> None:
        now = time.monotonic()
        if now - self.last >= self.interval:
            self.last = now
            print(f"[{format_elapsed(now - self.start)}] {message}", flush=True)


_GRID_UNIT_MM = {0: 0.001, 1: 1.0, 2: 0.0254, 3: 25.4}  # mic, mm, mil, inch


def _read_main_grid_mm_api(bridge: FusionBridge) -> float | None:
    """Main grid via ``adsk.electron.Board.grid``; None if the API can't say.

    Same values the ULP reads (``distance`` in ``unitdist`` units; GridUnits
    0 mic / 1 mm / 2 mil / 3 inch), without writing and RUNning a ULP — so no
    ``RUN`` dispatch to arm the execute-channel latch.
    """
    script = "\n".join([
        "import adsk.core, adsk.electron",
        "def run(_context):",
        "    b = adsk.electron.Board.cast(adsk.core.Application.get().activeProduct)",
        "    if b:",
        "        print('__GRID__ %r %d' % (b.grid.distance, int(b.grid.unitdist)))",
        "    else:",
        "        print('__GRID__ none')",
    ])
    try:
        msg = bridge.execute(script).get("message", "") or ""
    except FusionError:
        return None
    parts = msg.split("__GRID__", 1)[-1].split() if "__GRID__" in msg else []
    if len(parts) < 2:
        return None
    try:
        grid = float(parts[0]) * _GRID_UNIT_MM.get(int(parts[1]), 1.0)
    except ValueError:
        return None
    return grid if grid > 0 else None


def _read_main_grid_mm(bridge: FusionBridge) -> float:
    """Read the visible EAGLE main grid distance in millimeters."""
    grid = _read_main_grid_mm_api(bridge)
    if grid is not None:
        return grid
    return _read_main_grid_mm_ulp(bridge)


def _read_main_grid_mm_ulp(bridge: FusionBridge) -> float:
    """Main grid via a temporary ULP in the Fusion scratch dir (any build)."""
    out_path = fusion_scratch_path("steinmetz_grid_main.txt")
    ulp_path = fusion_scratch_path("steinmetz_grid_main.ulp")
    out_fwd = out_path.replace("\\", "/")
    ulp_fwd = ulp_path.replace("\\", "/")
    ulp = f'''output("{out_fwd}", "wt") {{
  board(B) {{
    printf("%.12f\\n", B.grid.distance);
    printf("%d\\n", B.grid.unitdist);
  }}
}}
'''
    run_cmd = f"Electron.run \"RUN '{ulp_fwd}';\""
    script = "\n".join([
        "import adsk.core, os",
        "def run(_context):",
        "    app = adsk.core.Application.get()",
        f"    ulp_path = {ulp_path!r}",
        f"    out_path = {out_path!r}",
        "    os.makedirs(os.path.dirname(ulp_path), exist_ok=True)",
        "    try:",
        "        os.remove(out_path)",
        "    except OSError:",
        "        pass",
        "    with open(ulp_path, 'w') as f:",
        f"        f.write({ulp!r})",
        f"    app.executeTextCommand({run_cmd!r})",
        "    print('__GRID_START__')",
        "    try:",
        "        print(open(out_path).read())",
        "    except FileNotFoundError:",
        "        print('__GRID_MISSING__')",
        "    print('__GRID_END__')",
    ])
    msg = bridge.execute(script).get("message", "") or ""
    if "__GRID_START__" not in msg or "__GRID_END__" not in msg:
        raise RuntimeError(f"could not parse Fusion grid response: {msg!r}")
    body = msg.split("__GRID_START__", 1)[1].split("__GRID_END__", 1)[0].strip()
    if "__GRID_MISSING__" in body:
        raise RuntimeError("Fusion did not produce a main-grid response")
    try:
        lines = body.splitlines()
        grid = float(lines[0].strip())
        unitdist = int(lines[1].strip())
    except (IndexError, ValueError) as exc:
        raise RuntimeError(f"invalid Fusion main-grid response: {body!r}") from exc
    grid *= _GRID_UNIT_MM.get(unitdist, 1.0)
    if grid <= 0:
        raise RuntimeError(f"Fusion returned a non-positive main grid: {grid:g}")
    return grid


def _resolve_grid_step(mode: str, main_grid: float) -> float | None:
    if mode == "none":
        return None
    if mode == "grid":
        return main_grid
    if mode == "fine":
        return main_grid / 10.0
    raise ValueError(f"unknown grid mode {mode!r}")


def mst_len(points: list[tuple[float, float]]) -> float:
    """Euclidean minimum-spanning-tree length = the ratsnest length of one net."""
    n = len(points)
    if n < 2:
        return 0.0
    dist = [math.inf] * n
    dist[0] = 0.0
    used = [False] * n
    total = 0.0
    for _ in range(n):
        u = min((d, i) for i, d in enumerate(dist) if not used[i])[1]
        used[u] = True
        total += dist[u]
        ux, uy = points[u]
        for v in range(n):
            if not used[v]:
                d = math.hypot(points[v][0] - ux, points[v][1] - uy)
                if d < dist[v]:
                    dist[v] = d
    return total


def mst_edges(points: list[tuple[float, float]]) -> list[tuple[int, int]]:
    """The edges (index pairs) of the Euclidean MST — the drawn airwire segments.

    Same Prim's tree as :func:`mst_len`; this returns the segments so crossings
    can be tested. A planar Euclidean MST never self-crosses, so crossings only
    ever arise *between* nets.
    """
    n = len(points)
    if n < 2:
        return []
    dist = [math.inf] * n
    dist[0] = 0.0
    parent = [-1] * n
    used = [False] * n
    edges: list[tuple[int, int]] = []
    for _ in range(n):
        u = min((d, i) for i, d in enumerate(dist) if not used[i])[1]
        used[u] = True
        if parent[u] != -1:
            edges.append((parent[u], u))
        ux, uy = points[u]
        for v in range(n):
            if not used[v]:
                d = math.hypot(points[v][0] - ux, points[v][1] - uy)
                if d < dist[v]:
                    dist[v] = d
                    parent[v] = u
    return edges


def _same(p, q, eps: float = 1e-6) -> bool:
    return abs(p[0] - q[0]) < eps and abs(p[1] - q[1]) < eps


def _orient(a, b, c) -> float:
    """>0 if c is left of a->b, <0 if right, 0 if collinear (2D cross product)."""
    return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])


def segments_cross(s1, s2) -> bool:
    """True iff two airwire segments *properly* intersect.

    Segments that merely share an endpoint (the common case at a net's star)
    or just touch/overlap collinearly do not count — only a genuine X-crossing.
    """
    (p1, p2), (p3, p4) = s1, s2
    if _same(p1, p3) or _same(p1, p4) or _same(p2, p3) or _same(p2, p4):
        return False
    d1, d2 = _orient(p3, p4, p1), _orient(p3, p4, p2)
    d3, d4 = _orient(p1, p2, p3), _orient(p1, p2, p4)
    # Strict straddle both ways. A zero (an endpoint touching the other line, a
    # T-junction or collinear overlap) is not a genuine X, so it does not count.
    return d1 * d2 < 0 and d3 * d4 < 0


def _project(poly, axis):
    vals = [p[0] * axis[0] + p[1] * axis[1] for p in poly]
    return min(vals), max(vals)


def _poly_axes(poly):
    for i, p in enumerate(poly):
        q = poly[(i + 1) % len(poly)]
        ex, ey = q[0] - p[0], q[1] - p[1]
        n = math.hypot(ex, ey)
        if n > 1e-12:
            yield (-ey / n, ex / n)


def polygons_overlap(a, b, clearance: float = 0.0) -> bool:
    """Separating-axis overlap for convex placement polygons.

    ``clearance`` is treated as a required gap along at least one separating
    axis. This avoids the false positives caused by testing a 45° part's enlarged
    axis-aligned bounding box against its neighbors.
    """
    for axis in list(_poly_axes(a)) + list(_poly_axes(b)):
        amin, amax = _project(a, axis)
        bmin, bmax = _project(b, axis)
        if amax + clearance <= bmin or bmax + clearance <= amin:
            return False
    return True


class Placer:
    def __init__(self, board: Board, ignore_nets: list[str], clearance: float,
                 margin: float, cross_weight: float = 2.0,
                 only: list[str] | None = None,
                 halo_weight: float = 0.0, halo_gap: float = 0.5,
                 edge_weight: float = 0.0, edge_margin: float = 2.0,
                 orientation_weight: float = 0.15,
                 grid_step: float | None = None,
                 grid_mode: str = "fine",
                 bridge: FusionBridge | None = None,
                 poured: set[str] | None = None,
                 hidden: set[str] | None = None,
                 locked: set[str] | None = None,
                 include_nets: list[str] | None = None):
        self.b = board
        self.clearance = clearance
        self.margin = margin
        self.cross_weight = cross_weight
        self.halo_weight = halo_weight
        self.halo_gap = halo_gap
        self.edge_weight = edge_weight
        self.edge_margin = edge_margin
        self.orientation_weight = orientation_weight
        self.fusion_grid_step = None
        if grid_step is None and grid_mode != "none":
            if bridge is None:
                raise RuntimeError("grid snapping requires a live Fusion bridge")
            self.fusion_grid_step = _read_main_grid_mm(bridge)
            grid_step = _resolve_grid_step(grid_mode, self.fusion_grid_step)
        self.grid_mode = grid_mode
        self.grid_step = grid_step if grid_step and grid_step > 0 else None
        self.net_pads = board.net_pads()
        # Plane nets: pours first (when the board has any), names as fallback,
        # plus nets whose airwires the user has hidden in Fusion. Nets named in
        # include_nets count either way.
        self.poured = set(poured) if poured is not None else None
        include = list(include_nets or ())
        hidden = {n for n in hidden or ()
                  if not any(fnmatch.fnmatch(n, p) for p in include)}
        self.ignore = {sid for sid, pads in self.net_pads.items()
                       if is_power(board.signals.get(sid, ""), len(pads), ignore_nets,
                                   self.poured, include)
                       or board.signals.get(sid, "") in hidden}
        # original centers; pads move rigidly relative to these
        self.orig = {eid: (e.x, e.y) for eid, e in board.elements.items()}

        # place ONLY the selected parts (globs ok); freeze everything else. The
        # frozen set is "all but these", so the selected parts flow against a
        # fixed board.
        self.only = list(only or [])
        picked = {eid for eid, e in board.elements.items()
                  if any(fnmatch.fnmatch(e.name, p) for p in self.only)}
        # Locked parts stay where they are: Fusion refuses to move them
        # ("device is locked"), so freeze them up front instead of finding out
        # from a refused MOVE.
        locked = set(locked or ())
        self.locked_skipped = sorted(board.elements[e].name for e in picked
                                     if board.elements[e].name in locked)
        picked = {e for e in picked if board.elements[e].name not in locked}
        self.anchors = set(board.elements) - picked
        self.movable = [e for e in board.elements if e not in self.anchors]
        # Selected parts with no net in the objective: nothing pulls them, so
        # they are not optimized. [(part name, [its ignored nets])]
        self.unscored = []
        for eid in self.movable:
            sids = {p.signal_id for p in board.pads_of(eid)} & set(self.net_pads)
            if sids <= self.ignore:
                self.unscored.append((board.elements[eid].name,
                                      sorted(board.signals.get(s, "?") for s in sids)))
        self.unscored.sort()
        # Mirrored (bottom-side) parts rotate the opposite way; the angle field
        # may not capture mirror state, so leave their orientation alone.
        self.mirrored = {eid for eid, e in board.elements.items() if e.mirror}
        # per-part net cache: eid -> [(sid, own_pad_offsets, other_pads)]
        self._enets_cache: dict[int, list] = {}
        self._vec: VecEngine | None = None      # built on first place/improve

    def _engine(self) -> VecEngine:
        if self._vec is None:
            self._vec = VecEngine(self)
        return self._vec

    # ----- airwire scoring -------------------------------------------------

    @staticmethod
    def _rot(dx: float, dy: float, a: float) -> tuple[float, float]:
        """Apply what Fusion's ``ROTATE R<a>`` does to a pad offset.

        Counter-clockwise-positive, matching EAGLE/Fusion's ``ROTATE Rn`` —
        confirmed against a live board: a ``ROTATE R90`` moved every pad of a
        rotated part to ``(-dy, dx)`` (the pad-position gate re-checks this for
        every rotated part). The four right angles use an exact integer remap (no
        sin/cos round-off); any other step (e.g. 45°) falls back to trig, with
        the 0.1 mm pad-position tolerance absorbing the round-off.
        """
        a %= 360
        if a == 0:
            return (dx, dy)
        if a == 90:
            return (-dy, dx)
        if a == 180:
            return (-dx, -dy)
        if a == 270:
            return (dy, -dx)
        rad = math.radians(a)
        c, s = math.cos(rad), math.sin(rad)
        return (dx * c - dy * s, dx * s + dy * c)

    def _pad_global(self, pad, centers, rotations=None):
        """Global position of ``pad`` given each element's centre and rotation.

        The pad's offset from its element origin (taken in the board's current
        orientation) is rotated by the element's chosen 90°-step delta, then
        placed at the new centre. ``rotations`` is ``eid -> delta_deg`` (absent
        or 0 => translation only, the original behaviour).
        """
        eid = pad.element_id
        ox, oy = self.orig[eid]
        dx, dy = pad.x - ox, pad.y - oy
        a = rotations.get(eid, 0) if rotations else 0
        if a:
            dx, dy = self._rot(dx, dy, a)
        cx, cy = centers[eid]
        return (cx + dx, cy + dy)

    def airwire(self, centers, rotations=None) -> float:
        total = 0.0
        for sid, pads in self.net_pads.items():
            if sid in self.ignore:
                continue
            total += mst_len([self._pad_global(p, centers, rotations) for p in pads])
        return total

    def _airwire_segments(self, centers, rotations=None):
        """Every drawn airwire segment, as ((x1,y1),(x2,y2)) pairs."""
        segs = []
        for sid, pads in self.net_pads.items():
            if sid in self.ignore:
                continue
            pts = [self._pad_global(p, centers, rotations) for p in pads]
            for i, j in mst_edges(pts):
                segs.append((pts[i], pts[j]))
        return segs

    def crossings(self, centers, rotations=None) -> int:
        """Number of pairs of airwire segments that properly cross."""
        segs = self._airwire_segments(centers, rotations)
        n = 0
        for i in range(len(segs)):
            for j in range(i + 1, len(segs)):
                if segments_cross(segs[i], segs[j]):
                    n += 1
        return n

    def _cost(self, centers, rotations) -> float:
        """Length-primary objective: airwire length + a modest crossing penalty."""
        return (self.airwire(centers, rotations)
                + self.cross_weight * self.crossings(centers, rotations))

    # ----- per-part (incremental) scoring ----------------------------------

    def _eid_nets(self, eid):
        """Cached ``[(sid, own_pad_offsets, other_pads)]`` for eid's non-ignored
        nets — the data needed to score eid's own airwire at any (centre, angle)
        without touching the other elements' geometry.
        """
        cached = self._enets_cache.get(eid)
        if cached is not None:
            return cached
        ox, oy = self.orig[eid]
        by_sid: dict[int, list] = {}
        for pad in self.b.pads_of(eid):
            sid = pad.signal_id
            if sid in self.ignore:
                continue
            by_sid.setdefault(sid, []).append((pad.x - ox, pad.y - oy))
        entries = [(sid, own, [p for p in self.net_pads[sid] if p.element_id != eid])
                   for sid, own in by_sid.items()]
        self._enets_cache[eid] = entries
        return entries

    def _incident_nets(self, eid) -> list[int]:
        """Distinct non-ignored signal_ids touching ``eid``."""
        return [sid for sid, _, _ in self._eid_nets(eid)]

    def _part_airwire_at(self, eid, c, a, centers, rotations) -> float:
        """Airwire of ONLY eid's incident nets, with eid hypothetically at centre
        ``c`` and rotation-delta ``a`` (all other pads read from centers/rotations).

        This is the separable objective: moving one part changes only its own
        nets, so greedy descent on this equals coordinate descent on the global
        :meth:`airwire`, evaluated over the handful of nets that actually change.
        """
        total = 0.0
        cx, cy = c
        for sid, own, others in self._eid_nets(eid):
            pts = []
            for ox, oy in own:
                rx, ry = self._rot(ox, oy, a) if a else (ox, oy)
                pts.append((cx + rx, cy + ry))
            for p in others:
                pts.append(self._pad_global(p, centers, rotations))
            total += mst_len(pts)
        return total

    @staticmethod
    def _centroid(points: list[tuple[float, float]]) -> tuple[float, float]:
        return (sum(p[0] for p in points) / len(points),
                sum(p[1] for p in points) / len(points))

    def _part_orientation_penalty_at(self, eid, a, centers, rotations) -> float:
        """Tie-break two-terminal parts toward the direction of their anchors.

        A 2-pin passive connected to two IC pins often has a very flat airwire
        objective: several rotations can differ by only microns after the centre
        is moved. The pure MST length then accepts visually wrong cardinal
        rotations around a 45° IC. This returns a small length-like penalty that
        is zero when the part's directed pad vector points at the two connected
        anchor centroids, and grows as it points away. It is deliberately small
        and only participates in optimization; printed airwire remains pure MST.
        """
        entries = self._eid_nets(eid)
        if len(entries) != 2:
            return 0.0

        own_pts = []
        other_pts = []
        for _sid, own, others in entries:
            if not own or not others:
                return 0.0
            own_pts.append(self._centroid(list(own)))
            other_pts.append(self._centroid([
                self._pad_global(p, centers, rotations) for p in others
            ]))

        ox0, oy0 = own_pts[0]
        ox1, oy1 = own_pts[1]
        ovx, ovy = self._rot(ox1 - ox0, oy1 - oy0, a)
        tvx = other_pts[1][0] - other_pts[0][0]
        tvy = other_pts[1][1] - other_pts[0][1]
        olen = math.hypot(ovx, ovy)
        tlen = math.hypot(tvx, tvy)
        if olen < 1e-9 or tlen < 1e-9:
            return 0.0

        cos_delta = max(-1.0, min(1.0, (ovx * tvx + ovy * tvy) / (olen * tlen)))
        return olen * (1.0 - cos_delta)

    def _part_cost_at(self, eid, c, a, centers, rotations) -> float:
        return (self._part_airwire_at(eid, c, a, centers, rotations)
                + self.orientation_weight
                * self._part_orientation_penalty_at(eid, a, centers, rotations))

    def _part_airwire(self, eid, centers, rotations) -> float:
        """eid's own airwire at its current centre/rotation."""
        a = rotations.get(eid, 0.0) if rotations else 0.0
        return self._part_airwire_at(eid, centers[eid], a, centers, rotations)

    def _pins(self, eid) -> int:
        return len(self.b.pads_of(eid))

    # ----- geometry / legality ---------------------------------------------

    def _bbox(self, eid, c, rotations=None):
        x1, y1, x2, y2 = self.b.placement_bbox(eid)
        a = self.b.elements[eid].angle + (rotations.get(eid, 0) if rotations else 0)
        if a:
            corners = [self._rot(x1, y1, a), self._rot(x2, y1, a),
                       self._rot(x2, y2, a), self._rot(x1, y2, a)]
            xs = [p[0] for p in corners]
            ys = [p[1] for p in corners]
            x1, y1, x2, y2 = min(xs), min(ys), max(xs), max(ys)
        return (c[0] + x1, c[1] + y1, c[0] + x2, c[1] + y2)

    def _placement_boxes(self, eid):
        boxes = self.b.exclude_boxes.get(eid)
        if boxes:
            return [ContactBox(min(b.x1 for b in boxes), min(b.y1 for b in boxes),
                               max(b.x2 for b in boxes), max(b.y2 for b in boxes))]
        boxes = self.b.contact_boxes.get(eid)
        if boxes:
            return boxes
        return [ContactBox(*self.b.placement_bbox(eid))]

    def _polys(self, eid, c, rotations=None):
        a = self.b.elements[eid].angle + (rotations.get(eid, 0) if rotations else 0)
        polys = []
        for b in self._placement_boxes(eid):
            corners = [(b.x1, b.y1), (b.x2, b.y1), (b.x2, b.y2), (b.x1, b.y2)]
            if a:
                corners = [self._rot(x, y, a) for x, y in corners]
            polys.append([(c[0] + x, c[1] + y) for x, y in corners])
        return polys

    def _snap(self, c):
        """Snap an element origin to the requested placement grid, if any."""
        if not self.grid_step:
            return c
        g = self.grid_step
        return (round(round(c[0] / g) * g, 6),
                round(round(c[1] / g) * g, 6))

    def _on_grid(self, c) -> bool:
        if not self.grid_step:
            return True
        sx, sy = self._snap(c)
        return abs(c[0] - sx) < 1e-6 and abs(c[1] - sy) < 1e-6

    def _fits(self, eid, c, placed, rotations=None):
        if eid in self.movable and not self._on_grid(c):
            return False
        bb = self._bbox(eid, c, rotations)
        bx0, by0, bx1, by1 = self.b.outline
        if not (bb[0] >= bx0 + self.margin and bb[1] >= by0 + self.margin
                and bb[2] <= bx1 - self.margin and bb[3] <= by1 - self.margin):
            return False
        g = self.clearance
        polys = self._polys(eid, c, rotations)
        for oe, oc in placed.items():
            o = self._bbox(oe, oc, rotations)
            if (bb[2] + g <= o[0] or o[2] + g <= bb[0]
                    or bb[3] + g <= o[1] or o[3] + g <= bb[1]):
                continue
            for p in polys:
                if any(polygons_overlap(p, q, g)
                       for q in self._polys(oe, oc, rotations)):
                    return False
        return True

    @staticmethod
    def _rect_gap(a, b) -> float:
        """Smallest axis-aligned gap between two rects (negative if overlapping)."""
        dx = max(a[0] - b[2], b[0] - a[2])
        dy = max(a[1] - b[3], b[1] - a[3])
        if dx > 0 and dy > 0:
            return math.hypot(dx, dy)
        return max(dx, dy)

    # ----- optional spreading / edge cost ----------------------------------

    def _spread_penalty(self, centers, rotations) -> float:
        """Soft whitespace: quadratic penalty when two movable hard boxes are
        closer than ``halo_gap·sqrt(min pin count)`` — spreads parts for fanout
        room. The required gap sits *above* the hard clearance, so this only ever
        pushes beyond the DRC minimum. 0 when ``halo_weight`` is 0.
        """
        if not self.halo_weight:
            return 0.0
        pen = 0.0
        mv = self.movable
        for i in range(len(mv)):
            bi = self._bbox(mv[i], centers[mv[i]], rotations)
            pi = self._pins(mv[i])
            for j in range(i + 1, len(mv)):
                bj = self._bbox(mv[j], centers[mv[j]], rotations)
                req = self.clearance + self.halo_gap * math.sqrt(min(pi, self._pins(mv[j])))
                sep = self._rect_gap(bi, bj)
                if sep < req:
                    short = req - max(sep, 0.0)
                    pen += self.halo_weight * short * short
        return pen

    def _edge_penalty(self, centers, rotations) -> float:
        """Soft board-edge margin: quadratic penalty inside ``edge_margin`` of the
        outline. 0 when ``edge_weight`` is 0."""
        if not self.edge_weight:
            return 0.0
        pen = 0.0
        bx0, by0, bx1, by1 = self.b.outline
        for eid in self.movable:
            bb = self._bbox(eid, centers[eid], rotations)
            for g in (bb[0] - bx0, bb[1] - by0, bx1 - bb[2], by1 - bb[3]):
                if g < self.edge_margin:
                    short = self.edge_margin - max(g, 0.0)
                    pen += self.edge_weight * short * short
        return pen

    def _global_cost(self, centers, rotations) -> float:
        """Full placement objective: airwire + crossing penalty + optional
        halo/edge spreading. Equals :meth:`_cost` when halo/edge weights are 0."""
        orient = 0.0
        if self.orientation_weight:
            orient = self.orientation_weight * sum(
                self._part_orientation_penalty_at(eid, rotations.get(eid, 0.0),
                                                  centers, rotations)
                for eid in self.movable)
        return (self.airwire(centers, rotations)
                + self.cross_weight * self.crossings(centers, rotations)
                + orient
                + self._spread_penalty(centers, rotations)
                + self._edge_penalty(centers, rotations))

    # ----- placement -------------------------------------------------------

    @staticmethod
    def _angle_steps(step: float) -> list[float]:
        """Candidate rotations 0..360 in increments of ``step`` degrees.

        ``90`` -> ``[0, 90, 180, 270]``; ``45`` -> eight orientations; etc. A
        step that doesn't divide 360 is rounded to the nearest whole count.
        """
        if step <= 0:
            raise ValueError("rotation step must be positive")
        n = max(1, round(360.0 / step))
        return [round(i * (360.0 / n), 6) for i in range(n)]

    def _fp_name(self, eid):
        """Footprint (package) name — the key for same-footprint swaps."""
        pkg = self.b.packages.get(self.b.elements[eid].package_object_id)
        return pkg.get("name") if pkg else None

    def _anchor_dist(self, pt) -> float:
        if not self.anchors:
            return 0.0
        return min(math.hypot(pt[0] - self.orig[a][0], pt[1] - self.orig[a][1])
                   for a in self.anchors)

    def _implied_centers(self, eid, a, centers, rotations):
        """For rotation-delta ``a``, the element-origin each connection *wants*:
        ``other_pad_global - rot(own_pad_offset, a)``. Their centroid is the
        ideal (unconstrained) centre and the origin of the ring search."""
        pts = []
        for sid, own, others in self._eid_nets(eid):
            for ox, oy in own:
                rx, ry = self._rot(ox, oy, a) if a else (ox, oy)
                for p in others:
                    gx, gy = self._pad_global(p, centers, rotations)
                    pts.append((gx - rx, gy - ry))
        return pts

    def _placement_order(self) -> list[int]:
        """Most-constrained first: highest pin count (least positional slack),
        tiebreak by ideal-centre distance to the nearest anchor, then name."""
        def key(eid):
            implied = self._implied_centers(eid, 0.0, self.orig, {})
            if implied:
                ox = sum(p[0] for p in implied) / len(implied)
                oy = sum(p[1] for p in implied) / len(implied)
                d = self._anchor_dist((ox, oy))
            else:
                d = math.inf
            return (-self._pins(eid), d, self.b.elements[eid].name)
        return sorted(self.movable, key=key)

    def place(self, pos_step: float = 0.5, angle_step: float = 90.0,
              span: float = 3.0, max_disp=None,
              progress: Progress | None = None):
        """Optimal-region placement, in three steps:

        1. **ideal** — each part at the ``(rotation, centre)`` minimizing its OWN
           airwire, legal against the frozen anchors only (overlaps *between*
           movable parts allowed — this is the per-part lower bound);
        2. **spread** — remove those overlaps by minimal-displacement pushing, so
           parts barely leave their ideal spots;
        3. **settle** — coordinate descent: re-place each part at its optimal
           region against ALL the others, iterated, recovering the airwire the
           spread cost and resolving the contention a single greedy pass can't.

        Returns ``(centers, rotations)``.

        The loops run in the vectorized numpy engine (``placevec.VecEngine``) —
        same objective, same pipeline (seed -> spread -> settle -> legalize ->
        settle -> legalize, with the hard legality guarantee Fusion's MOVE
        needs), evaluated per candidate *block* instead of per candidate. The
        scalar per-part scoring/legality methods on this class remain the
        readable spec the engine is validated against.
        """
        eng = self._engine()
        centers, deltas = eng.place(pos_step, angle_step, span, max_disp,
                                    progress)
        return eng.to_dicts(centers, deltas)

    def improve(self, centers, rotations, *, nudge: float = 1.5,
                pos_step: float = 0.5, angle_step: float = 90.0,
                passes: int = 6, allow_swap: bool = True, max_disp=None,
                progress: Progress | None = None):
        """Zero-temperature quench: sweep parts, accept only strict global-cost
        improvements. Move set: nudge within a ``±nudge`` box, rotate, and
        same-footprint swap. Resolves the residual coupling the per-part seed
        can't see (two parts contending for one spot). Deterministic and
        terminating (strict improvement, fixed order). Returns ``(centers,
        rotations)``.

        Runs in the vectorized engine: a candidate is compared on exactly the
        global-cost terms its move can change (its own nets' airwire, the
        crossings touching those nets' segments, the orientation terms of
        net-sharing neighbors, its halo/edge terms) — the rest cancels out of
        the strict-improvement test, so the accepted moves match the scalar
        full-cost sweep at a fraction of the work.
        """
        eng = self._engine()
        ca, da = eng.to_state(centers, rotations)
        ca, da = eng.improve(ca, da, nudge, pos_step, angle_step, passes,
                             allow_swap, max_disp, progress)
        return eng.to_dicts(ca, da)


def resolve_clearance(bridge: FusionBridge, given: float | None,
                      expect_doc: str | None = None) -> tuple[float, str]:
    """``(gap in mm, where it came from)``: ``--clearance``, else the board's own
    clearance (the larger of its net classes and design rules), else a fallback."""
    if given is not None:
        return given, "--clearance"
    try:
        r = boardapi.read_clearance(bridge, expect_doc)
    except FusionError as exc:
        if "expected a name containing" in str(exc):
            raise
        r = {"net_class": None, "pad_pad": None, "clearance": None}
    if r["clearance"] is None:
        return _FALLBACK_CLEARANCE, "default; the board's own clearance could not be read"
    show = lambda v: "not read" if v is None else f"{v:g}"
    return r["clearance"], (f"board: net class {show(r['net_class'])}, "
                            f"design rules {show(r['pad_pad'])}")


def main():
    started = time.monotonic()
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--strategy", choices=(*strategies.STRATEGIES, "anneal"), default="airwire",
                    help="placement strategy (default: airwire)")
    ap.add_argument("--steps", type=int, default=40000, help="annealing trials (default: 40000)")
    ap.add_argument("--seed", type=int, default=2040, help="annealing random seed (default: 2040)")
    ap.add_argument("--pair", action="append", default=[], metavar="PART=ANCHOR",
                    help="pull shared pads together, even on planes "
                         "(anchor must be frozen unless annealing)")
    ap.add_argument("--dry-run", action="store_true",
                    help="preview moves without writing or running Fusion DRC")
    ap.add_argument("--rotate", type=float, default=90.0, metavar="DEG",
                    help="rotation granularity in degrees (default: 90). Rotation "
                         "is always on; --rotate 1 lets parts rotate freely in 1° "
                         "steps, --rotate 45 in 45° steps, etc.")
    ap.add_argument("--cross-weight", type=float, default=2.0, metavar="MM",
                    help="airwire-crossing penalty in mm (default: 2.0; length "
                         "stays primary, this only breaks near-ties)")
    ap.add_argument("--only", nargs="+", default=[], metavar="REF",
                    help="override the Fusion selection with this explicit ref "
                         "list (globs ok); handy for scripted/repeat runs")
    ap.add_argument("--ignore-nets", nargs="+", default=[], metavar="PAT",
                    help="extra net-name patterns to exclude from airwire scoring")
    ap.add_argument("--include-nets", nargs="+", default=[], metavar="PAT",
                    help="net-name patterns to count in airwire scoring even though "
                         "they look like power or plane nets, e.g. VCC VSS")
    ap.add_argument("--clearance", type=float, default=None, metavar="MM",
                    help="ComponentExcludeTop/Bottom gap between parts in mm "
                         "(default: the board's own clearance, the larger of its net "
                         "classes and design rules)")
    ap.add_argument("--margin", type=float, default=1.0,
                    help="keep parts this far inside the board edge in mm (default: 1.0)")
    ap.add_argument("--refine-only", action="store_true",
                    help="quench the CURRENT layout only (no re-seed); implies a "
                         "bounded --max-displacement (default 5 mm if unset)")
    ap.add_argument("--pos-step", type=float, default=0.5, metavar="MM",
                    help="position granularity of the per-part search and nudge "
                         "(default: 0.5)")
    ap.add_argument("--span", type=float, default=3.0, metavar="MM",
                    help="how far past the first legal ring the search explores "
                         "(default: 3.0)")
    ap.add_argument("--nudge", type=float, default=1.5, metavar="MM",
                    help="quench nudge half-window in mm (default: 1.5)")
    ap.add_argument("--quench-passes", type=int, default=6, metavar="N",
                    help="max quench sweeps (default: 6; stops early on no change)")
    ap.add_argument("--max-displacement", type=float, default=None, metavar="MM",
                    help="cap each part within this distance of its original "
                         "position (default: unbounded)")
    grid_group = ap.add_mutually_exclusive_group()
    ap.set_defaults(grid_mode="fine")
    grid_group.add_argument("--grid", dest="grid_mode", action="store_const",
                            const="grid",
                            help="snap placed origins to Fusion's main grid")
    grid_group.add_argument("--nogrid", dest="grid_mode", action="store_const",
                            const="none",
                            help="do not snap placed origins to a Fusion grid "
                                 "(default snaps to main grid / 10)")
    ap.add_argument("--halo-weight", type=float, default=0.0, metavar="W",
                    help="soft ComponentExcludeTop/Bottom spreading penalty for fanout room "
                         "(default: 0 = off)")
    ap.add_argument("--halo-gap", type=float, default=0.5, metavar="MM",
                    help="base spreading gap, scaled by sqrt(pin count) (default: 0.5)")
    ap.add_argument("--edge-weight", type=float, default=0.0, metavar="W",
                    help="soft board-edge margin penalty (default: 0 = off)")
    ap.add_argument("--edge-margin", type=float, default=2.0, metavar="MM",
                    help="edge soft-margin distance in mm (default: 2.0)")
    ap.add_argument("--no-drc", action="store_true",
                    help="skip Fusion's design rule check before and after the write")
    ap.add_argument("--doc", default=None, metavar="NAME",
                    help="refuse unless the active document's name contains NAME "
                         "(guards against writing to another open design)")
    args = ap.parse_args()
    if args.rotate <= 0:
        ap.error("--rotate step must be a positive number of degrees")

    if args.steps < 1:
        ap.error("--steps must be positive")
    if args.strategy == "airwire" and args.pair:
        ap.error("--pair requires --strategy affinity, congestion, escape or anneal")
    if args.strategy == "affinity" and not args.pair:
        ap.error("--strategy affinity requires at least one --pair PART=ANCHOR")
    if args.pos_step <= 0 or args.nudge < 0 or args.quench_passes < 0:
        ap.error("use positive --pos-step, nonnegative --nudge and --quench-passes")

    def setting(label: str, value: str) -> None:
        print(f"{label + ':':<15} {value}")

    bridge = FusionBridge().connect()
    # The selection IS the input. --only is just a manual override of it; with
    # neither, there's nothing to place.
    if args.only:
        only = list(args.only)
        setting("Selected", f"{len(only)} ({', '.join(only)})")
    else:
        only = read_selection(bridge)
        if not only:
            print("Nothing selected — no placement. In Fusion's Board editor, "
                  "GROUP-select the parts to place (rubber-band Group tool), "
                  "then re-run.")
            return
        setting("Selected", f"{len(only)} ({', '.join(only)})")

    # Fusion's own view through the object API (Fusion 2707 and later): airwires,
    # pours, locked parts. None on a build without it - the placer then runs
    # on the MCP read alone, as before.
    live = _read_live(bridge, args.doc)
    if live is not None:
        setting("Document", live["doc"]["name"])
    board = read_board(bridge)
    clearance, source = resolve_clearance(bridge, args.clearance, args.doc)
    setting("Clearance", f"{clearance:g} mm ({source})")
    placer = Placer(board, args.ignore_nets, clearance, args.margin,
                    args.cross_weight, only=only,
                    halo_weight=args.halo_weight, halo_gap=args.halo_gap,
                    edge_weight=args.edge_weight, edge_margin=args.edge_margin,
                    grid_mode=args.grid_mode, bridge=bridge,
                    poured=boardapi.poured_nets(live) if live else None,
                    hidden=boardapi.hidden_nets(live) if live else None,
                    locked={n for n, e in live["elements"].items() if e["locked"]}
                    if live else None, include_nets=args.include_nets)
    if placer.locked_skipped:
        setting("Locked", f"{', '.join(placer.locked_skipped)} (left in place)")
    if placer.fusion_grid_step is None:
        setting("Placement grid", "off")
    else:
        mode_desc = "grid/10" if args.grid_mode == "fine" else args.grid_mode
        grid_desc = f"{placer.grid_step:g} mm ({mode_desc})"
        setting("Fusion grid", f"{placer.fusion_grid_step:g} mm")
        setting("Placement grid", grid_desc)
    setting("Rotation step", f"{args.rotate:g} deg")
    progress = Progress(started)

    if not placer.movable:
        print(f"None of those refs matched a part on the board: {', '.join(only)}")
        return

    setting("Board", f"{board.outline[2]-board.outline[0]:.0f} x "
            f"{board.outline[3]-board.outline[1]:.0f} mm · {len(board.elements)} parts · "
            f"{len(board.net_pads())} nets ({len(placer.ignore)} power/plane ignored)")
    plane = sorted(board.signals.get(sid, "?") for sid in placer.ignore)
    how = ("pours, then names" if placer.poured else
           "names and pin count" + ("" if live is None else "; no pours on the board"))
    setting("Plane nets", f"{', '.join(plane) or 'none'} (by {how})")
    try:
        targets = (anneal.pairs(placer, args.pair) if args.strategy == "anneal"
                   else strategies.pair_targets(placer, args.pair))
    except ValueError as exc:
        ap.error(str(exc))
    paired = {board.elements[e].name for e in targets}
    if args.strategy != "airwire":
        setting("Strategy", args.strategy)
        if paired:
            setting("Pad pairs", ", ".join(args.pair))
    skipped = set() if args.strategy == "anneal" else {name for name, _ in placer.unscored} - paired
    placing = sorted(board.elements[e].name for e in placer.movable
                     if board.elements[e].name not in skipped)
    setting("Placing", f"{', '.join(placing) or 'none'} ({len(placer.anchors)} parts frozen)")
    if skipped:
        setting("Not optimized", ", ".join(
            f"{n} ({', '.join(nets) or 'no nets'})" for n, nets in placer.unscored if n in skipped))
        if any(nets for n, nets in placer.unscored if n in skipped):
            print("  These parts are only on power/plane nets, which don't count. "
                  "Use --include-nets to place them.")
    drc_before = None
    if live is not None and not args.no_drc and not args.dry_run:
        try:
            drc_before = drc_mod.check(bridge, board, expect_doc=args.doc)
        except FusionError as exc:
            print(f"DRC before the write failed ({exc}); continuing without it.")

    before_len = placer.airwire(placer.orig)
    before_cross = placer.crossings(placer.orig)
    progress.log("optimizing placement")
    md = args.max_displacement
    if args.strategy == "anneal":
        if args.refine_only and md is None:
            md = 5.0
        setting("Annealing", f"{args.steps} trials, seed {args.seed}")
        try:
            final, rotations = anneal.anneal(
                placer, steps=args.steps, seed=args.seed, angle_step=args.rotate,
                max_disp=md, targets=targets, progress=progress)
        except ValueError as exc:
            ap.error(str(exc))
    elif args.refine_only:
        # Quench the layout as it sits, bounded so it stays "your placement, tidied".
        md = md if md is not None else 5.0
        final = dict(placer.orig)
        rotations = {e: 0.0 for e in placer.movable}
        final, rotations = placer.improve(final, rotations, nudge=args.nudge,
                                          pos_step=args.pos_step, angle_step=args.rotate,
                                          passes=args.quench_passes, max_disp=md,
                                          progress=progress)
    else:
        final, rotations = placer.place(pos_step=args.pos_step, angle_step=args.rotate,
                                        span=args.span, max_disp=args.max_displacement,
                                        progress=progress)
        final, rotations = placer.improve(final, rotations, nudge=args.nudge,
                                          pos_step=args.pos_step, angle_step=args.rotate,
                                          passes=args.quench_passes,
                                          max_disp=args.max_displacement,
                                          progress=progress)
    if args.strategy not in ("airwire", "anneal"):
        progress.log(f"refining for {args.strategy}")
        setting("Airwire seed", str(strategies.metrics(placer, final, rotations, targets)))
        try:
            final, rotations = strategies.refine(
                placer, final, rotations, args.strategy, targets, nudge=args.nudge,
                pos_step=args.pos_step, angle_step=args.rotate, passes=args.quench_passes,
                max_disp=md, progress=progress)
        except ValueError as exc:
            ap.error(str(exc))
        setting("Refined", str(strategies.metrics(placer, final, rotations, targets)))
    progress.log("scoring final placement")
    after_len = placer.airwire(final, rotations)
    after_cross = placer.crossings(final, rotations)
    pct = (100 * (before_len - after_len) / before_len) if before_len else 0.0
    print(f"\nSignal-airwire: {before_len:.1f} mm  ->  {after_len:.1f} mm  ({pct:+.0f}%)")
    print(f"Airwire crossings: {before_cross}  ->  {after_cross}\n")
    plane_names = {board.signals.get(sid, "") for sid in placer.ignore}

    # Each action: (name, nx, ny, |d|, delta_deg, eid). A part appears if it
    # would move or rotate.
    actions = []
    move_threshold = 1e-6 if args.strategy == "anneal" else 0.01
    for eid in placer.movable:
        ox, oy = placer.orig[eid]
        nx, ny = final[eid]
        d = math.hypot(nx - ox, ny - oy)
        rot = rotations.get(eid, 0) % 360
        if d > move_threshold or rot:
            actions.append((board.elements[eid].name, round(nx, 4), round(ny, 4),
                            d, rot, eid))
    actions.sort(key=lambda m: m[0])
    for name, nx, ny, d, rot, _ in actions:
        tag = f"  R{rot:g}" if rot else ""
        print(f"  {name:<5} -> ({nx:>8.2f}, {ny:>8.2f})   |d|={d:6.1f}{tag}")
    n_move = sum(1 for a in actions if a[3] > move_threshold)
    n_rot = sum(1 for a in actions if a[4])
    print(f"\n{n_move} part(s) move, {n_rot} rotate.")

    if args.dry_run:
        print("Dry run. No placement commands or Fusion DRC issued.")
        return

    # ROTATE (relative, preserves mirror) then MOVE — both pivot on the element
    # origin, so order is immaterial to the final pad positions. The part name
    # MUST be single-quoted for ROTATE: a bare `ROTATE R90 R4` is silently a
    # no-op (the parser doesn't bind the object), unlike MOVE which takes it bare.
    cmds = []
    for name, nx, ny, d, rot, _ in actions:
        if rot:
            cmds.append(f"ROTATE R{rot:g} '{name}'")
        if d > move_threshold:
            cmds.append(f"MOVE {name} ({nx} {ny})")
    # Live DRC's violation mode decides where a MOVE lands. In Push mode (what
    # Fusion 2707.1.23 came up in after a restart) a move that passes through
    # a neighbour is deflected and still reports success: measured 2026-12-02,
    # C4, C5 and R1 landed 0.2-0.3 mm off target. Ignore mode lands every part
    # exactly; the user's mode is put back afterwards.
    restore_mode = None
    mode = bridge.violation_mode() if cmds else None
    if mode and mode != "Ignore Violators":
        now = bridge.set_violation_mode("Ignore Violators")
        if now == "Ignore Violators":
            restore_mode = mode
            print(f"Violation mode: {mode} -> Ignore Violators for the moves "
                  "(restored afterwards).")
        else:
            print(f"WARNING: could not switch the violation mode from {mode} to Ignore "
                  f"Violators (Fusion reports {now}); parts may land off target.")
    progress.log(f"applying {len(cmds)} command(s) over the bridge")
    print(f"\nApplying {len(cmds)} command(s) over the bridge...")
    try:
        applied = bridge.run_eagle_batch(cmds, grid="MM")
    finally:
        if restore_mode:
            back = bridge.set_violation_mode(restore_mode)
            if back != restore_mode:
                print(f"WARNING: violation mode is now {back}; it was {restore_mode}. "
                      "Set it back in Fusion's navigation toolbar.")

    # With the command API the envelope carries per-command results; report
    # anything Fusion refused (2 failed, 3 not executed) before verifying, so a
    # pad mismatch below isn't mistaken for a transform bug. Without the API
    # (Electron.run, no echo) there is nothing to report here.
    refused = [r for r in (applied.get("commands") or {}).get("results", [])
               if r.get("status") in (CMD_FAILED, CMD_NOT_EXECUTED)]
    if refused:
        print(f"Fusion refused {len(refused)} command(s):")
        for r in refused:
            kind = "failed" if r["status"] == CMD_FAILED else "not executed"
            print(f"  {r['command']}  [{kind}]")
            for m in r.get("messages") or []:
                print(f"    {m}")
        if any("Ignore Violator" in m for r in refused for m in r.get("messages") or []):
            print("  Live DRC refused the moves. Turn on Ignore Violators in Fusion "
                  "(it resets every time Fusion restarts) and rerun.")

    progress.log("verifying written placement")
    after_board = read_board(bridge)
    by_name = after_board.by_name()
    ok = sum(1 for name, nx, ny, _, _, _ in actions
             if name in by_name
             and math.hypot(by_name[name].x - nx, by_name[name].y - ny) < 0.05)
    print(f"Verified {ok}/{len(actions)} parts landed within 0.05 mm.")

    # The hard gate: a part's predicted pad positions must match the board's
    # after the transform. This catches a wrong rotation sign or an unhandled
    # mirror — failures that MOVE-landing alone would miss.
    bad = []
    for name, nx, ny, d, rot, eid in actions:
        e2 = by_name.get(name)
        if e2 is None:
            bad.append(name)
            continue
        pred = sorted(placer._pad_global(p, final, rotations)
                      for p in placer.b.pads_of(eid))
        actual = sorted((p.x, p.y) for p in after_board.pads_of(e2.object_id))
        if not _pads_match(pred, actual):
            bad.append(name)
    if bad:
        print(f"WARNING: pad positions disagree with the board for: {', '.join(bad)}")
        if refused:
            print("  Fusion refused some of the commands (see above), so these parts "
                  "were not fully moved. Inspect them before saving.")
        else:
            print("  The rotate/move transform may not match Fusion (mirror or angle "
                  "sign). Inspect these parts before saving.")
    else:
        print(f"Pad-position check passed for all {len(actions)} part(s).")
    # Fusion's own numbers next to the model's: its airwires (the ratsnest it
    # draws, which also knows about copper already routed) and its DRC.
    if live is not None:
        _report_fusion(bridge, args, live, plane_names, after_len, after_board,
                       [a[0] for a in actions], drc_before)
    print(f"Elapsed: {format_elapsed(time.monotonic() - started)}")
    print("Changes are unsaved — save in Fusion to keep them.")


def _read_live(bridge: FusionBridge, expect_doc: str | None) -> dict | None:
    """``boardapi.read_live``, or None when this build can't answer.

    A document-name mismatch (``--doc``) is not swallowed: it must stop the run.
    """
    try:
        return boardapi.read_live(bridge, expect_doc)
    except FusionError as exc:
        if "expected a name containing" in str(exc):
            raise
        print(f"Object API read unavailable ({str(exc)[:120]}); using the MCP read only.")
        return None


def _report_fusion(bridge, args, live, plane_names, model_after, after_board,
                   moved, drc_before) -> None:
    """Print Fusion's airwire totals before/after and the DRC result."""
    # On an imported board Fusion's incremental ratsnest after MOVE can
    # change during runDrc. Report the same state the check evaluated.
    res = None
    if not args.no_drc:
        try:
            res = drc_mod.check(bridge, after_board, expect_doc=args.doc)
        except FusionError as exc:
            print(f"DRC after the write failed: {exc}")
    try:
        after_live = boardapi.read_live(bridge, args.doc)
    except FusionError as exc:
        print(f"Could not re-read Fusion's airwires: {exc}")
    else:
        _report_airwires(live, after_live, plane_names, model_after)
    if res is None:
        return
    _report_drc(res, drc_before, after_board, moved)


def _report_airwires(live, after_live, plane_names, model_after):
    b_sig = boardapi.airwire_total(live, plane_names)
    a_sig = boardapi.airwire_total(after_live, plane_names)
    b_all, a_all = boardapi.airwire_total(live), boardapi.airwire_total(after_live)
    print(f"Fusion airwires, signal nets: {b_sig:.1f} mm  ->  {a_sig:.1f} mm   "
          f"(model after: {model_after:.1f} mm)")
    print(f"Fusion airwires, all nets:    {b_all:.1f} mm  ->  {a_all:.1f} mm   "
          f"({len(live['airwires'])} -> {len(after_live['airwires'])} airwires)")
    if abs(a_sig - model_after) > 0.05:
        routed = sorted(n for n, s in after_live["signals"].items()
                        if n not in plane_names and (s["wires"] or s["vias"]))
        print("  Fusion and the model differ"
              + (f": {', '.join(routed)} already have copper, which the MST model "
                 "does not see." if routed else
                 " on an unrouted board - run `steinmetz airwires` to see which net."))


def _report_drc(res, drc_before, after_board, moved):
    new = drc_mod.attribute(drc_mod.new_errors(drc_before["errors"] if drc_before else [],
                                               res["errors"]),
                            drc_mod.part_points(after_board))
    mine = drc_mod.near_parts(new, moved, 3.0) if moved else []
    n_before = len(drc_before["active"]) if drc_before else 0
    print(f"DRC ({res['seconds']:.2f} s): {n_before} -> {len(res['active'])} active "
          f"error(s); {len(new)} new, {len(mine)} of them within 3 mm of a moved part.")
    for line in drc_mod.format_lines(new, limit=20):
        print(line)
    if new:
        print("  The placement is written; nothing was rolled back. Fix or re-place "
              "before saving.")


def _pads_match(pred, actual, tol: float = 0.1) -> bool:
    """Two sorted pad-position lists agree within ``tol`` (rotation permutes the
    set, sorting both canonicalizes it)."""
    if len(pred) != len(actual):
        return False
    return all(abs(p[0] - q[0]) <= tol and abs(p[1] - q[1]) <= tol
               for p, q in zip(pred, actual))


if __name__ == "__main__":
    main()
