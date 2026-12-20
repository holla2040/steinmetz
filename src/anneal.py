"""Seeded simulated annealing with temporary overlap and legal incumbents.

Coordinates are in mm and angles are deltas from the input footprints.
The accepted state never mutates the Board. Only the checked final state
may be passed to Fusion. The callback receives independent snapshots.
"""
from __future__ import annotations

import math
import random
from dataclasses import dataclass

from strategies import validate


@dataclass
class Frame:
    step: int
    temperature: float
    accepted: int
    wire: float
    proximity: float
    overlap: float
    centers: dict
    rotations: dict
    phase: str


def pairs(p, specs):
    """Bind pad-to-pad proximity terms. Either endpoint may move."""
    refs = p.b.by_name()
    result = {}
    for spec in specs:
        a, sep, b = spec.partition("=")
        if not sep or a not in refs or b not in refs or a == b:
            raise ValueError(f"expected two different existing parts, got {spec!r}")
        i, j = refs[a].object_id, refs[b].object_id
        if i not in p.movable or i in result:
            raise ValueError(f"{a} must be movable and appear as a target only once")
        shared = []
        for pad in p.b.pads_of(i):
            pins = [q for q in p.b.pads_of(j) if q.signal_id == pad.signal_id]
            if pins:
                shared.append((pad, pins))
        if not shared:
            raise ValueError(f"{spec} has no shared net")
        result[i] = (j, shared)
    return result


def _overlap(a, b, gap):
    dx = min(a[2], b[2]) - max(a[0], b[0]) + gap
    if dx <= 1e-9:
        return 0.
    dy = min(a[3], b[3]) - max(a[1], b[1]) + gap
    return dx*dy if dy > 1e-9 else 0.


def _scatter(p, rng, xy, rot, limits):
    """Distribute footprints around the perimeter, with larger packages first."""
    x0, y0, x1, y1 = p.b.outline
    board = (x0, y0, x1, y1)
    spacing = max(.8, p.clearance)
    occupied = [p._bbox(i, xy[i]) for i in p.anchors]
    order = list(p.movable)
    rng.shuffle(order)

    def size(i):
        a, b, c, d = limits(i, rot[i])
        return (c-a)*(d-b)

    for i in sorted(order, key=size, reverse=True):
        a, b, c, d = limits(i, rot[i])
        for attempt in range(10000):
            # Expand the sampling region only when the inner ring fills up.
            pad = min(x1-x0, y1-y0) * (.24 + .08*(attempt//50))
            side = rng.randrange(4)
            if side < 2:
                x = rng.uniform(x0-pad, x1+pad) - (a+c)/2
                y = (y0-d-rng.uniform(1, pad+1) if side == 0
                     else y1-b+rng.uniform(1, pad+1))
            else:
                x = (x0-c-rng.uniform(1, pad+1) if side == 2
                     else x1-a+rng.uniform(1, pad+1))
                y = rng.uniform(y0-pad, y1+pad) - (b+d)/2
            x, y = p._snap((x, y))
            rect = (x+a, y+b, x+c, y+d)
            if (_overlap(rect, board, spacing) or
                    any(_overlap(rect, other, spacing) for other in occupied)):
                continue
            xy[i] = (x, y)
            occupied.append(rect)
            break
        else:
            raise ValueError("cannot stage parts outside the board")
    return order


def anneal(p, *, steps=40000, seed=2040, angle_step=90, max_disp=None,
           targets=None, observe=None, progress=None, keepouts=(), overlap_area=None,
           offboard=False):
    """Search by changing a part, swapping origins or translating a pair.

    With offboard=True, randomized staging and sequential insertion precede
    the trials. Step-zero frames show both phases. Only in-bounds poses are
    eligible for the final layout, and the input stays available for comparison.

    The score is the exact non-plane pad MST, twice the paired pad distances
    and a rising penalty for overlapping clearance envelopes. Keepouts are
    fixed board-coordinate boxes independent of the netlist. For fixtures
    with different obstacles per board face, overlap_area(boxes, changed)
    can supply the overlap involving at least one changed part, counted once.
    """
    from place import mst_len

    if steps < 1 or not p.movable or (max_disp is not None and max_disp < 0):
        raise ValueError("need movable parts, positive steps and a nonnegative displacement")
    if offboard and max_disp is not None:
        raise ValueError("off-board initialization requires unrestricted movement")
    rng = random.Random(seed)
    targets = targets or {}
    angles = p._angle_steps(angle_step)
    xy = dict(p.orig)
    rot = {i: 0. for i in p.movable}
    moving = set(p.movable)
    x0, y0, x1, y1 = p.b.outline
    radius = min(x1-x0, y1-y0)
    grid = p.grid_step or .025
    if radius <= 0:
        raise ValueError("invalid placement bounds")
    offsets = {}

    def limits(i, angle):
        key = i, angle
        if key not in offsets:
            offsets[key] = p._bbox(i, (0., 0.), {i: angle})
        return offsets[key]

    def bounded(i, pos, angle):
        a, b, c, d = limits(i, angle)
        left, bottom = x0+p.margin-a, y0+p.margin-b
        right, top = x1-p.margin-c, y1-p.margin-d
        if p.grid_step:
            left, bottom = (math.ceil(x/grid-1e-9)*grid for x in (left, bottom))
            right, top = (math.floor(x/grid+1e-9)*grid for x in (right, top))
        if left > right+1e-9 or bottom > top+1e-9:
            return None
        pos = p._snap((max(left, min(right, pos[0])), max(bottom, min(top, pos[1]))))
        if max_disp is not None and math.dist(pos, p.orig[i]) > max_disp+1e-9:
            return None
        return pos

    def box(i):
        x, y = xy[i]
        a, b, c, d = limits(i, rot.get(i, 0.))
        return x+a, y+b, x+c, y+d

    for i in p.movable:
        if offboard:
            rot[i] = 0. if i in p.mirrored else rng.choice(angles)
            continue
        for angle in ([0.] if i in p.mirrored else angles):
            pos = bounded(i, p.orig[i], angle)
            if pos is not None:
                xy[i], rot[i] = pos, angle
                break
        else:
            raise ValueError(f"no in-bounds starting pose for {p.b.elements[i].name}")
    boxes = {i: box(i) for i in xy}
    nets = {s: pads for s, pads in p.net_pads.items() if s not in p.ignore and len(pads) > 1}
    incident = {i: {s for s, pins in nets.items() if any(q.element_id == i for q in pins)}
                for i in moving}
    adjacent = {i: {j for j, (k, _) in targets.items() if i in (j, k)} for i in moving}

    def wire(s):
        pts = [p._pad_global(pin, xy, rot) for pin in nets[s]]
        return math.dist(*pts) if len(pts) == 2 else mst_len(pts)

    def proximity(i):
        length = 0.
        for pad, pins in targets[i][1]:
            point = p._pad_global(pad, xy, rot)
            length += min(math.dist(point, p._pad_global(q, xy, rot)) for q in pins)
        return length

    if overlap_area and keepouts:
        raise ValueError("include keepouts in the supplied overlap model")

    def area(ids):
        if overlap_area:
            return overlap_area(boxes, ids)
        total = 0.
        for i in ids:
            a = boxes[i]
            for j, b in boxes.items():
                if j not in ids or j < i:
                    total += _overlap(a, b, p.clearance)
            for b in keepouts:
                total += _overlap(a, b, p.clearance)
        return total

    if offboard:
        order = _scatter(p, rng, xy, rot, limits)
        boxes = {i: box(i) for i in xy}

        def staging_frame(phase):
            if observe:
                observe(Frame(0, 0., 0, p.airwire(xy, rot),
                              sum(proximity(i) for i in targets), area(moving),
                              xy.copy(), rot.copy(), phase))

        staging_frame("Off board")
        # Start from the scattered state. Use the current pin positions,
        # including those still outside, to score each insertion.
        for i in order:
            candidates = []
            poses = [0.] if i in p.mirrored else angles
            for _ in range(16):
                angle = rng.choice(poses)
                pos = bounded(i, (rng.uniform(x0, x1), rng.uniform(y0, y1)), angle)
                if pos is not None:
                    candidates.append((pos, angle))
            # A very large footprint may have just one fitting orientation.
            if not candidates:
                for angle in poses:
                    pos = bounded(i, ((x0+x1)/2, (y0+y1)/2), angle)
                    if pos is not None:
                        candidates.append((pos, angle))
                        break
            if not candidates:
                raise ValueError(f"no in-bounds pose for {p.b.elements[i].name}")

            def cost(pose):
                xy[i], rot[i] = pose
                boxes[i] = box(i)
                return (sum(wire(s) for s in incident[i])
                        + 2*sum(proximity(j) for j in adjacent[i]) + 3*area({i}))

            xy[i], rot[i] = min(candidates, key=cost)
            boxes[i] = box(i)
            staging_frame("Placing")

    lengths = {s: wire(s) for s in nets}
    distances = {i: proximity(i) for i in targets}
    length, near, overlap = sum(lengths.values()), sum(distances.values()), area(moving)
    accepted = 0
    best = None
    best_score = math.inf

    def remember():
        nonlocal best, best_score
        if overlap <= 1e-8 and length+2*near < best_score:
            if area(moving) == 0:
                best_score = length+2*near
                best = xy.copy(), rot.copy()

    def emit(step, temp, phase):
        if observe:
            observe(Frame(step, temp, accepted, length, near, max(0., overlap),
                          xy.copy(), rot.copy(), phase))

    remember()
    start = max(1., radius*.35)
    emit(0, start, "Initial")
    sample = max(1, steps//400)
    for step in range(1, steps+1):
        t = step/steps
        temp = start*(.003/start)**t
        jump = max(grid, radius*.37*(.008**t))
        strength = .6 * (4000 ** min(1., 1.6*t))
        i = rng.choice(p.movable)
        kind = rng.random()
        a = rot[i]
        if i not in p.mirrored and (kind < .18 or rng.random() < .08):
            a = rng.choice(angles)
        x, y = xy[i]
        proposal = {}
        if kind < .18 and len(angles) > 1 and i not in p.mirrored:
            pass  # rotate about the footprint origin
        elif kind < .27 and len(p.movable) > 1:
            j = rng.choice(p.movable)
            proposal[j] = (xy[i], rot[j])
            x, y = xy[j]
        elif kind < .34 and t < .7:
            x, y = rng.uniform(x0, x1), rng.uniform(y0, y1)
        else:
            dx, dy = rng.gauss(0, jump), rng.gauss(0, jump)
            if kind > .85 and adjacent[i]:
                k = rng.choice(sorted(adjacent[i]))
                j = targets[k][0] if k == i else k
                if j in moving:
                    proposal[j] = ((xy[j][0]+dx, xy[j][1]+dy), rot[j])
            x, y = x+dx, y+dy
        proposal[i] = ((x, y), a)
        ids = proposal.keys()
        poses = {j: (bounded(j, pos, angle), angle) for j, (pos, angle) in proposal.items()}
        if all(pos is not None for pos, _ in poses.values()) and any(
                poses[j] != (xy[j], rot[j]) for j in ids):
            old = {j: (xy[j], rot[j], boxes[j]) for j in ids}
            old_area = area(ids)
            for j, pose in poses.items():
                xy[j], rot[j] = pose
                boxes[j] = box(j)
            delta_area = area(ids)-old_area
            # At low temperature most proposals collide. Skip their MSTs
            # only when even removing all incident costs couldn't help.
            touched = set().union(*(incident[j] for j in ids))
            links = set().union(*(adjacent[j] for j in ids))
            budget = -temp*math.log(max(1e-300, rng.random()))
            before = sum(lengths[s] for s in touched) + 2*sum(distances[k] for k in links)
            keep = False
            if delta_area*strength-before <= budget:
                nw = {s: wire(s) for s in touched}
                nd = {k: proximity(k) for k in links}
                dw = sum(v-lengths[s] for s, v in nw.items())
                dn = sum(v-distances[k] for k, v in nd.items())
                keep = dw + 2*dn + strength*delta_area <= budget
            if keep:
                lengths.update(nw)
                distances.update(nd)
                length, near, overlap = length+dw, near+dn, overlap+delta_area
                accepted += 1
                remember()
            else:
                for j in ids:
                    xy[j], rot[j], boxes[j] = old[j]
        if step % sample == 0:
            phase = "Explore" if t < .24 else "Separate" if t < .62 else "Polish"
            emit(step, temp, phase)
            if progress:
                progress.tick(f"annealing {step}/{steps}, {max(0,overlap):.2f} mm² overlap")
    # A nearly legal layout can stall at the end of cooling. Relocate the
    # smaller participant of each remaining conflict to a free grid site.
    # Never trade a legal incumbent for an unverified repair.
    if overlap > 1e-8:
        def size(i):
            a, b, c, d = boxes[i]
            return (c-a)*(d-b)

        for i in sorted(p.movable, key=size):
            if not area({i}):
                continue
            original = xy[i], rot[i], boxes[i]
            site = None
            local_best = math.inf
            stride = max(grid, radius/90)
            # Limit worst-case work for impossible layouts and fine angular steps.
            limit = min(1+int(max(x1-x0, y1-y0)/stride),
                        max(1, int(math.sqrt(100000/len(angles)))))
            for ring in range(1, limit+1):
                for k in range(-ring, ring+1):
                    for dx, dy in ((k, ring), (k, -ring), (ring, k), (-ring, k)):
                        pos = original[0][0]+stride*dx, original[0][1]+stride*dy
                        for a in ([0.] if i in p.mirrored else angles):
                            candidate = bounded(i, pos, a)
                            if candidate is None or math.dist(candidate, pos) > grid:
                                continue
                            xy[i], rot[i] = candidate, a
                            boxes[i] = box(i)
                            if area({i}):
                                continue
                            score = (sum(wire(s) for s in incident[i])
                                     + 2*sum(proximity(k) for k in adjacent[i]))
                            if score < local_best:
                                local_best, site = score, (candidate, a, boxes[i])
                if site is not None:
                    break
            xy[i], rot[i], boxes[i] = site or original
            if site:
                overlap = area(moving)
                length = p.airwire(xy, rot)
                near = sum(proximity(k) for k in targets)
                remember()
                emit(steps, 0., "Repair")
    if best is None:
        raise ValueError("no legal annealed layout found, try more steps or another seed")
    xy, rot = best
    validate(p, xy, rot, max_disp)
    length = p.airwire(xy, rot)
    near, overlap = sum(proximity(i) for i in targets), 0.
    emit(steps, 0., "Best legal")
    return xy, rot
