"""Optional placement objectives. All searches start at Steinmetz's airwire solution.

Coordinates and penalties use mm. The route estimates use signal MST edges
and a single projected layer. They never create traces or call Fusion.
"""
from __future__ import annotations

import math
from collections import defaultdict
from dataclasses import dataclass

import numpy as np

STRATEGIES = ("airwire", "affinity", "congestion", "escape")
TILE = 2.0
TRACE_WIDTH = 0.15
PAIR_WEIGHT = 4.0
BLOCKED_WEIGHT = 6.0


@dataclass(frozen=True)
class Pair:
    anchor: int
    pads: list[tuple[np.ndarray, np.ndarray]]


def pair_targets(placer, specs):
    """Map movable id to (pad offset, fixed same-net pin positions) entries.

    A deliberate local exception to plane filtering. Do not connect every
    capacitor on a plane to every IC or infer ownership from a ref prefix.
    """
    refs = placer.b.by_name()
    targets = {}
    for spec in specs:
        part, sep, anchor = spec.partition("=")
        if not sep or part not in refs or anchor not in refs:
            raise ValueError(f"expected an existing PART=ANCHOR pair, got {spec!r}")
        e, a = refs[part].object_id, refs[anchor].object_id
        if e not in placer.movable or a not in placer.anchors:
            raise ValueError(f"{spec} needs a movable part and a frozen anchor")
        if e in targets:
            raise ValueError(f"duplicate target for {part}")
        pins = defaultdict(list)
        for pad in placer.b.pads_of(a):
            pins[pad.signal_id].append((pad.x, pad.y))
        entries = []
        for pad in placer.b.pads_of(e):
            if pad.signal_id in pins:
                offset = np.array([pad.x, pad.y]) - placer.orig[e]
                entries.append((offset, np.array(pins[pad.signal_id])))
        if not entries:
            raise ValueError(f"{spec} has no shared net")
        targets[e] = Pair(a, entries)
    return targets


def _distance(placer, pair, positions, angle):
    total = np.zeros(len(positions))
    for offset, pins in pair.pads:
        pads = positions + placer._rot(*offset, angle)
        total += np.linalg.norm(pads[:, None] - pins, axis=2).min(axis=1)
    return total


def _demand(segments, origin):
    """Distribute each edge's length over tiles, sampling every <= half tile."""
    loads = defaultdict(float)
    for (ax, ay), (bx, by) in segments:
        dx, dy = bx - ax, by - ay
        length = math.hypot(dx, dy)
        count = max(1, math.ceil(2 * length / TILE))
        for k in range(count):
            t = (k + 0.5) / count
            cell = (math.floor((ax + dx*t - origin[0]) / TILE),
                    math.floor((ay + dy*t - origin[1]) / TILE))
            loads[cell] += length / (count * TILE)
    return loads


def _pressure(loads, fixed):
    # Increase of the sum of squared loads, dropping the fixed-only constant.
    return sum(v * (v + 2 * fixed.get(k, 0)) for k, v in loads.items())


def _boxes(placer, e, delta):
    """Rotated pad AABBs relative to the part origin, shape (pads, 4)."""
    angle = placer.b.elements[e].angle + delta
    boxes = []
    for b in placer.b.contact_boxes.get(e, []):
        corners = [placer._rot(x, y, angle) for x in (b.x1, b.x2) for y in (b.y1, b.y2)]
        xs, ys = zip(*corners)
        boxes.append((min(xs), min(ys), max(xs), max(ys)))
    return np.asarray(boxes, dtype=float).reshape(-1, 4)


def _blocked(segments, boxes, gap):
    """Which of the two octilinear paths hit a foreign pad?

    Broadcast (candidates, edges, 2, 2) against (candidates, pads, 4).
    Exempt boxes containing a terminal before inflating for trace clearance.
    Separating axes for a line and an AABB are X, Y and the line normal.
    """
    # Avoid a dense board-sized edges x pads temporary. Splitting the
    # edge axis preserves the independent two-path decision for each edge.
    batch = max(len(segments), len(boxes))
    chunk = max(1, 100_000 // max(1, batch * boxes.shape[1]))
    if segments.shape[1] > chunk:
        return np.concatenate([
            _blocked(segments[:, k:k+chunk], boxes, gap)
            for k in range(0, segments.shape[1], chunk)
        ], axis=1)
    a, b = segments[:, :, 0, None, :], segments[:, :, 1, None, :]
    lo, hi = boxes[:, None, :, :2], boxes[:, None, :, 2:]

    def terminal(pt):
        return ((lo - 1e-8 <= pt) & (pt <= hi + 1e-8)).all(axis=-1)

    foreign = ~(terminal(a) | terminal(b))
    mid = (hi + lo) / 2
    half = (hi - lo) / 2 + gap

    def hit(p, q):
        v = (q - p) / 2
        d = mid - (p + q) / 2
        reach = half + np.abs(v)
        within = (np.abs(d) <= reach).all(axis=-1)
        x, y = v[..., 0], v[..., 1]
        normal = np.abs(x * d[..., 1] - y * d[..., 0])
        radius = np.abs(x) * half[..., 1] + np.abs(y) * half[..., 0]
        return (foreign & within & (normal <= radius + 1e-10)).any(axis=-1)

    diag = np.sign(b - a) * np.min(np.abs(b - a), axis=-1, keepdims=True)
    return np.stack([hit(a, bend) | hit(bend, b) for bend in (a + diag, b - diag)],
                    axis=-1)


def _obstacles(p, centers, rotations, exclude=None):
    boxes = [_boxes(p, e, rotations.get(e, 0)) + np.tile(centers[e], 2)
             for e in centers if e != exclude]
    return np.concatenate(boxes) if boxes else np.empty((0, 4))


@dataclass(frozen=True)
class Metrics:
    pair_mm: float
    pressure: float
    blocked: int
    edges: int

    def __str__(self):
        return (f"paired pads {self.pair_mm:.2f} mm, tile pressure {self.pressure:.2f}, "
                f"blocked escapes {self.blocked}/{self.edges}")


def metrics(p, centers, rotations, targets):
    segments = np.asarray(p._airwire_segments(centers, rotations)).reshape(-1, 2, 2)
    pair = sum(_distance(p, ts, np.asarray([centers[e]]), rotations.get(e, 0))[0]
               for e, ts in targets.items())
    pads = _obstacles(p, centers, rotations)
    gap = p.clearance + TRACE_WIDTH / 2
    blocked = int(_blocked(segments[None], pads[None], gap).all(-1).sum())
    return Metrics(float(pair), _pressure(_demand(segments, p.b.outline), {}),
                   blocked, len(segments))


class _Escape:
    """A move can obstruct even a net whose endpoints both stayed put."""

    def __init__(self, p, e, centers, rotations, fixed):
        self.p, self.e = p, e
        self.gap = p.clearance + TRACE_WIDTH / 2
        self.pads = _obstacles(p, centers, rotations, e)
        # Already blocked by fixed obstacles in both directions? Moving this
        # part cannot help. Cache the remaining directions once per part.
        mask = _blocked(fixed[None], self.pads[None], self.gap)[0]
        keep = ~mask.all(-1)
        self.fixed, self.mask = fixed[keep], mask[keep]

    def score(self, positions, angle, own):
        moving = (_boxes(self.p, self.e, angle)[None]
                  + np.tile(positions, (1, 2))[:, None])
        on_own = (_blocked(own, self.pads[None], self.gap)
                  | _blocked(own, moving, self.gap))
        on_fixed = self.mask | _blocked(self.fixed[None], moving, self.gap)
        return on_own.all(-1).sum(-1) + on_fixed.all(-1).sum(-1)


def validate(p, centers, rotations, max_disp=None):
    """Fail closed before offering moves when legalization or a bound failed."""
    if centers.keys() != p.orig.keys():
        raise ValueError("layout does not cover the board")
    for e, c in centers.items():
        if e in p.anchors:
            if c != p.orig[e] or rotations.get(e, 0):
                raise ValueError(f"frozen part {p.b.elements[e].name} changed")
            continue
        name = p.b.elements[e].name
        if e in p.mirrored and rotations.get(e, 0):
            raise ValueError(f"mirrored part {name} rotated")
        if max_disp is not None and math.dist(c, p.orig[e]) > max_disp + 1e-9:
            raise ValueError(f"{name} exceeds the displacement limit")
        rest = {j: pos for j, pos in centers.items() if j != e}
        if not p._fits(e, c, rest, rotations):
            raise ValueError(f"no legal placement found for {name}")


def _windows(p, pair, radius):
    """For buried pads also try the closest point on the package perimeter."""
    a = pair.anchor
    x1, y1, x2, y2 = p._bbox(a, p.orig[a])
    for _, pins in pair.pads:
        for x, y in pins:
            yield (x, y)
            if min(x - x1, x2 - x, y - y1, y2 - y) >= radius:
                yield min(((x1, y), (x2, y), (x, y1), (x, y2)),
                          key=lambda pt: math.dist(pt, (x, y)))


def _refine_part(p, e, centers, rotations, strategy, pair, offsets,
                 angle_step, max_disp):
    eng = p._engine()
    ca, da = eng.to_state(centers, rotations)
    i = eng.idx[e]
    sctx = eng._score_ctx(i, ca, da)
    fctx = eng._fits_ctx(i, range(eng.N), ca, da)
    eng._segs = None
    fixed = eng._fixed_segs({n for n, _ in eng.part_nets[i]}, ca, da)
    if strategy == "congestion":
        loads = _demand(fixed, p.b.outline)
    elif strategy == "escape":
        escape = _Escape(p, e, centers, rotations, fixed)

    def score(pos, angle):
        # Preserve every base term including neighbor orientation and halo.
        cost = eng._own_terms(i, angle, pos, sctx, fixed, ca, da)
        if pair:
            cost += PAIR_WEIGHT * _distance(p, pair, pos, angle)
        if strategy != "affinity":
            _, own = eng._own_segs_batch(i, angle, pos, sctx)
            if strategy == "escape":
                cost += BLOCKED_WEIGHT * escape.score(pos, angle, own)
            else:
                cost += [_pressure(_demand(segs, p.b.outline), loads) for segs in own]
        return cost

    best = float(score(ca[i:i+1], da[i])[0])
    move = None
    # Local search for routing. Paired parts may jump globally to a window
    # around *any* matching anchor pin, including when both nets are planes.
    origins = [centers[e]]
    if pair:
        origins.extend(_windows(p, pair, offsets.max()))
    candidates = (np.array(origins)[:, None] + offsets).reshape(-1, 2)
    candidates = eng._unique_ordered(eng._snap_arr(candidates))
    if max_disp is not None:
        d = np.linalg.norm(candidates - p.orig[e], axis=1)
        candidates = candidates[d <= max_disp + 1e-9]
    for angle in eng._angles_for(i, angle_step):
        if not len(candidates):
            break
        legal = candidates[eng._fits_batch(i, angle, candidates, fctx)]
        # Bound the candidate x edge x pad arrays for the escape test.
        for k in range(0, len(legal), 32):
            pos = legal[k:k+32]
            costs = score(pos, angle)
            j = int(np.argmin(costs))
            if costs[j] < best - 1e-9:
                best = float(costs[j])
                move = (tuple(map(float, pos[j])), angle)
    if move is None:
        return False
    centers[e], rotations[e] = move
    return True


def refine(p, centers, rotations, strategy, targets, *, nudge=1.5, pos_step=0.5,
           angle_step=90.0, passes=3, max_disp=None, progress=None):
    """Improve a legal baseline without mutating the caller's layout or board."""
    if strategy not in STRATEGIES[1:] or (strategy == "affinity" and not targets):
        raise ValueError("choose congestion, escape, or affinity with at least one pair")
    if strategy == "escape" and not any(p.b.contact_boxes.values()):
        raise ValueError("escape requires board pad geometry")
    validate(p, centers, rotations, max_disp)
    centers, rotations = centers.copy(), rotations.copy()
    k = int(math.floor(nudge / pos_step + 1e-9))
    offsets = np.array([(x * pos_step, y * pos_step)
                        for x in range(-k, k+1) for y in range(-k, k+1)])
    order = [e for e in p._placement_order()
             if e in targets or (strategy != "affinity" and p._incident_nets(e))]
    for sweep in range(passes):
        changed = False
        for e in order:
            if progress:
                progress.tick(f"{strategy} pass {sweep+1}/{passes}, {p.b.elements[e].name}")
            if _refine_part(p, e, centers, rotations, strategy, targets.get(e),
                            offsets, angle_step, max_disp):
                changed = True
        if not changed:
            break
    validate(p, centers, rotations, max_disp)
    return centers, rotations
