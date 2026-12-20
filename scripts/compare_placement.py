"""Offline placement comparison. Run without Fusion or any file arguments.

Optional --feather takes the Adafruit Feather 32u4 Basic rev B EAGLE board
described in docs/placement-strategies.md. The importer uses rectangular
outline and package approximations.
"""
from __future__ import annotations

import argparse
import heapq
import math
import random
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from time import perf_counter

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import strategies
from board import Board, ContactBox, Element, Pad, pad_boxes
from place import Placer, mst_edges


def fanout(channels=6, reverse=False):
    """Fixed IC and connector, series resistors, a pad barrier and a bypass cap."""
    height = channels * 2 + 8
    b = Board({}, {}, {}, [], {}, {}, (0, 0, 32, height))

    def add(name, x, y, w, h, pins):
        eid = len(b.elements) + 1
        b.elements[eid] = Element(eid, name, x, y, 0, eid)
        b.packages[eid] = {"name": name.rstrip("0123456789")}
        b.exclude_boxes[eid] = [ContactBox(-w/2, -h/2, w/2, h/2)]
        b.contact_boxes[eid] = []
        for net, dx, dy in pins:
            b.contact_boxes[eid].append(ContactBox(dx-.3, dy-.3, dx+.3, dy+.3))
            if net:
                b.signals[net] = {101: "VCC", 102: "GND"}.get(net, f"N{net}")
                b.pads.append(Pad(eid, net, x + dx, y + dy))

    rows = [i - (channels - 1)/2 for i in range(channels)]
    add("U1", 6, height/2, 6, channels + 2,
        [(i+1, 2.7, y) for i, y in enumerate(rows)]
        + [(101, -2.7, -.6), (102, -2.7, .6)])
    add("J1", 28, height/2, 2, height - 4,
        [(i+51, -.7, y * (-2 if reverse else 2)) for i, y in enumerate(rows)])
    add("J2", 17, height/2, 1, channels+1, [(None, 0, y) for y in rows])
    for i in range(channels):
        add(f"R{i+1}", 21, 3+2*i, 2, 1, [(i+1, -.6, 0), (i+51, .6, 0)])
    add("C1", 12, 3, 2, 1, [(101, -.6, 0), (102, .6, 0)])
    return b, ["R*", "C1"], ["C1=U1"]


def eagle_model(xml):
    """Pad model for offline smoke tests. Both sides share a rectangular envelope."""
    wires = xml.findall("plain/wire[@layer='20']")
    xs = [float(w.get(k)) for w in wires for k in ("x1", "x2")]
    ys = [float(w.get(k)) for w in wires for k in ("y1", "y2")]
    packages = {(lib.get("name"), pkg.get("name")): pkg
                for lib in xml.findall("libraries/library")
                for pkg in lib.findall("packages/package")}
    b = Board({}, {}, {}, [], {}, {}, (min(xs), min(ys), max(xs), max(ys)))
    contacts = {}
    rules = {p.get("name"): p.get("value") for p in xml.findall("designrules/param")}
    for eid, el in enumerate(xml.findall("elements/element"), 1):
        pkg = packages[el.get("library"), el.get("package")]
        pads = [p for p in pkg if p.tag in ("smd", "pad")]
        if not pads:    # artwork
            continue
        name = el.get("name")
        rotation = el.get("rot", "R0")
        mirror = "M" in rotation
        angle = float(rotation.split("R")[-1]) * (-1 if mirror else 1)
        x, y = float(el.get("x")), float(el.get("y"))
        b.elements[eid] = Element(eid, name, x, y, angle, eid, mirror=mirror)
        b.packages[eid] = {"name": el.get("package")}
        geometry = {"smds": [], "pads": []}
        for pad in pads:
            data = {k: float(pad.get(k, 0)) for k in ("x", "y", "dx", "dy", "drill", "diameter")}
            data["angle"] = float(pad.get("rot", "R0").removeprefix("R"))
            if pad.get("shape") in ("long", "offset"):
                data["shape"] = pad.get("shape")
                key = "psElongation" + data["shape"].capitalize()
                data["elongation"] = float(rules.get(key, 100))
            geometry[pad.tag+"s"].append(data)
            dx, dy = Placer._rot(-data["x"] if mirror else data["x"], data["y"], angle)
            contacts[name, pad.get("name")] = (eid, x+dx, y+dy)
        boxes = pad_boxes(geometry)
        if mirror:
            boxes = [ContactBox(-a.x2, a.y1, -a.x1, a.y2) for a in boxes]
        b.contact_boxes[eid] = boxes
        b.exclude_boxes[eid] = [ContactBox(*b.copper_bbox(eid, pad=0.08))]
    for sid, net in enumerate(xml.findall("signals/signal"), 1):
        b.signals[sid] = net.get("name")
        refs = dict.fromkeys((p.get("element"), p.get("pad")) for p in net.findall("contactref"))
        for key in refs:
            eid, x, y = contacts[key]
            b.pads.append(Pad(eid, sid, x, y))
    return b


def feather(path):
    b = eagle_model(ET.parse(path).find("drawing/board"))
    return b, ["R*", "C7", "C9", "Y1"], ["C7=U2", "C9=IC1"]


# Held-out grid test. One layer, 0.15 mm track, no vias or rip-up.
PITCH = 0.15


def path(start, goal, bounds, blocked, net):
    """Four-neighbor A* on sites reserved by pads and already laid traces."""
    if blocked.get(start, net) != net or blocked.get(goal, net) != net:
        return None
    queue = [(0, 0, start)]
    parent = {start: None}
    dist = {start: 0}
    while queue:
        _, neg_g, node = heapq.heappop(queue)
        if node == goal:
            result = []
            while node is not None:
                result.append(node)
                node = parent[node]
            return result
        if dist[node] < -neg_g:
            continue
        x, y = node
        for x1, y1 in ((x+1, y), (x-1, y), (x, y+1), (x, y-1)):
            nxt = x1, y1
            if not (0 < x1 < bounds[0] and 0 < y1 < bounds[1]):
                continue
            g = 1 - neg_g
            if g >= dist.get(nxt, math.inf) or blocked.get(nxt, net) != net:
                continue
            parent[nxt], dist[nxt] = node, g
            h = abs(goal[0] - x1) + abs(goal[1] - y1)
            heapq.heappush(queue, (g + h, -g, nxt))
    return None


def reserve(blocked, cell, net):
    if blocked.get(cell, net) != net:
        net = None
    blocked[cell] = net


def route_check(p, centers, rotations, shuffles=0):
    """Count successful MST edges across routing orders on each layout."""
    def grid(point):
        return tuple(round(v/PITCH) for v in point)

    bounds = grid(p.b.outline[2:])
    pads = {}
    gap = p.clearance + PITCH/2
    for e, c in centers.items():
        pins = [(p._pad_global(pin, centers, rotations), pin.signal_id)
                for pin in p.b.pads_of(e)]
        for x1, y1, x2, y2 in strategies._boxes(p, e, rotations.get(e, 0)) + c*2:
            net = next((n for (x, y), n in pins if x1 <= x <= x2 and y1 <= y <= y2), None)
            for i in range(math.ceil((x1-gap)/PITCH), math.floor((x2+gap)/PITCH)+1):
                for j in range(math.ceil((y1-gap)/PITCH), math.floor((y2+gap)/PITCH)+1):
                    reserve(pads, (i, j), net)
    edges = []
    for net, pins in p.net_pads.items():
        if net in p.ignore:
            continue
        points = [p._pad_global(pin, centers, rotations) for pin in pins]
        for i, j in mst_edges(points):
            a, b = points[i], points[j]
            edges.append((math.dist(a, b), net, grid(a), grid(b)))
    results = []
    rng = random.Random(2040)
    orders = [edges, sorted(edges), sorted(edges, reverse=True)]
    orders.extend(rng.sample(edges, len(edges)) for _ in range(shuffles))
    for order in orders:
        blocked = pads.copy()
        passed = 0
        for _, net, start, end in order:
            track = path(start, end, bounds, blocked, net)
            if track:
                passed += 1
                for x, y in track:
                    for dx in (-1, 0, 1):
                        for dy in (-1, 0, 1):
                            reserve(blocked, (x+dx, y+dy), net)
        results.append(passed)
    return results


def compare(case, fixture, shuffles=0):
    board, only, pairs = fixture
    p = Placer(board, [], .1, 1, only=only, grid_step=.05, poured={"GND"})
    targets = strategies.pair_targets(p, pairs)
    print(f"\n{case} ({len(p.movable)} movable, {len(p.anchors)} frozen)")
    print("strategy     wire mm   X    pair mm   pressure   blocked    seconds   grid mean   successes by order")
    start = perf_counter()
    baseline = p.improve(*p.place())
    seed_time = perf_counter() - start
    for mode in (*strategies.STRATEGIES, "escape+pair"):
        t = perf_counter()
        if mode == "airwire":
            layout = baseline
        else:
            layout = strategies.refine(p, *baseline, mode.split("+")[0],
                                       targets if mode in ("affinity", "escape+pair") else {},
                                       passes=6)
        elapsed = seed_time + perf_counter() - t
        strategies.validate(p, *layout)
        m = strategies.metrics(p, *layout, targets)
        counts = route_check(p, *layout, shuffles)
        print(f"{mode:<12} {p.airwire(*layout):7.2f} {p.crossings(*layout):3d} "
              f"{m.pair_mm:9.2f} {m.pressure:10.2f} {m.blocked:5}/{m.edges:<5}"
              f" {elapsed:6.2f} {sum(counts)/len(counts):10.2f}   {counts}", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--feather", type=Path)
    parser.add_argument("--shuffles", type=int, default=0,
                        help="extra seeded random routing orders after input, short and long")
    args = parser.parse_args()
    compare("Fanout", fanout(), args.shuffles)
    compare("Reversed bus", fanout(8, reverse=True), args.shuffles)
    if args.feather:
        compare("Feather 32u4", feather(args.feather), args.shuffles)
