"""Placement and outer-layer routing for the Atlas-48 benchmark."""

import collections
import json
import math
import random
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import itertools

import atlas48 as a

OUT = a.ROOT / "four-layer"
BASE = {r: p[2] for r, p in a.PARTS.items()}


# Starting neighborhoods for the search. The headers never move.
def neighborhoods(x=69, y=42):
    p = dict(BASE)
    p.update(
        U1=(x, y),
        U2=(21, 15),
        U3=(34, 15),
        C4=(19, 11),
        C5=(24, 11),
        C6=(30, 11),
        C7=(37, 11),
        R15=(57, 19),
        R16=(62, 19),
        R4=(x + 12, y + 2),
        R5=(x + 12, y - 2),
        R7=(111, 14),
        R8=(106, 15),
        U4=(104, 42),
        C15=(106, 37),
        R10=(99, 37),
    )
    for j in range(4):
        p["R" + str(11 + j)] = (33, 41 + 4 * j)
        p["C" + str(16 + j)] = (40, 41 + 4 * j)
        u = [23, 53, 80, 110][j]
        v = 79 if j < 2 else 94
        p[f"Q{j + 1}"] = (u, v)
        p[f"R{18 + 2 * j}"] = (u - 5, v - 1)
        p[f"R{19 + 2 * j}"] = (u - 6, v + 3)
        p[f"D{j + 2}"] = (u + 5, v)
        p[f"C{j + 20}"] = (u + 6, v + 4)
    p.update(
        C1=(x - 13, y - 5),
        C2=(x - 11, y + 3),
        Y1=(x - 10, y - 1),
        R1=(x - 11, y + 7),
        C3=(x - 14, y + 10),
        C8=(x + 3.5, y - 8),
        C9=(x + 3, y + 8),
        C10=(x + 8, y - 5),
        C11=(x - 7.5, y + 6.5),
        C12=(x - 7.5, y - 5),
        C14=(x - 3, y - 8),
        L1=(x - 13, y + 13),
        C13=(x - 8, y + 12),
        R2=(x, y - 13),
        R3=(x, y + 13),
        D1=(x - 19, y - 10),
        R17=(x - 14, y - 10),
        U5=(49, 46),
        C24=(54.5, 46),
        R26=(47, 41),
        R9=(111, 42),
        R6=(x + 13, y - 6),
    )
    p.update(K1=(19, 90), K2=(49, 90))
    return p


FLIP = {"R4", "R5", "R6"}


def contacts(pos):
    pins = collections.defaultdict(list)
    for r, (m, v, _, cell, nets, attrs) in a.PARTS.items():
        x, y = pos[r]
        for n, (dx, dy, w, h, d) in zip(nets, a.pads(m)):
            sign = -1 if r in FLIP and pos is not BASE else 1
            pins[n].append(
                (
                    round(x + sign * dx, 4),
                    round(y + sign * dy, 4),
                    w,
                    h,
                    int(d > 0),
                    0
                    if pos is BASE and r == "U5"
                    else (1 if dx > 0 else -1)
                    if h == 0.28
                    else (2 if dy > 0 else -2)
                    if w == 0.28
                    else 0,
                )
            )
    return pins


def widths(n):
    return {"V12": 0.6, "GND": 0.45, "V3V3": 0.45, "AVDD": 0.45, "OUT4": 0.8, "OUT3": 0.6}.get(
        n, a.CLASSES[a.netclass(n)]
    )


def priority(n):
    if n in ("USB_DM", "USB_DP", "DM", "DP"):
        return 0
    if n in ("OSC_IN", "OSC_OUT"):
        return 1
    if n.startswith("OUT"):
        return 2
    if n in ("GND", "V3V3", "V12"):
        return 3
    if a.netclass(n) == "ANALOG":
        return 4
    if n == "AVDD":
        return 5
    return 6


def usb(p):
    x, y = p["U1"]
    neg = [
        (x + 13, y + 2),
        (91.5, x + y + 15 - 91.5),
        (91.5, 22.25),
        (109, 4.75),
        (111.5, 4.75),
        (112.75, 6),
    ]
    pos = [
        (x + 13, y - 2),
        (x + 15.50, y - 2),
        (91, x + y + 13.50 - 91),
        (91, 22),
        (108.75, 4.25),
        (113.5, 4.25),
        (115.25, 6),
    ]
    return {n: [(*xy, 0) for xy in nodes] for n, nodes in [("DM", neg), ("DP", pos)]}


def run(pos, seed=0, via=720, bend=35, solver=None, first=()):
    pins = contacts(pos)
    rng = random.Random(seed)

    def rank(n):
        if n in first:
            return (-1, first.index(n))
        return (priority(n), rng.random() if seed else 0)

    order = sorted(pins, key=rank)
    chunks = []
    pair = usb(pos) if pos is not BASE else {}
    for n in order:
        ps = pins[n]
        chunks.append(f"{n} {widths(n)} {len(ps)}")
        chunks.extend(" ".join(map(str, p)) for p in ps)
        points = pair.get(n, [])
        chunks.append(str(len(points)))
        for x, y, z in points:
            chunks.append(f"{x} {y}")
    if solver is None:
        solver = (["wsl.exe", "-d", "Ubuntu", "--"] if sys.platform == "win32" else []) + [
            "/tmp/atlas48-route"
        ]
    proc = subprocess.run(
        solver + [str(via), str(bend)],
        text=True,
        capture_output=True,
        check=False,
        input="\n".join(chunks) + "\n",
    )
    if proc.returncode and (proc.returncode != 1 or not proc.stderr.strip()):
        raise RuntimeError(proc.stderr or "Router failed")
    paths = []
    for ln in proc.stdout.splitlines():
        name, width, *nodes = ln.split()
        points = []
        for node in nodes:
            x, y, z = map(int, node.split(","))
            points.append((x / 8, y / 8, z))
        paths.append((name, float(width), points))
    return paths, proc.stderr.strip().splitlines()


def edges(paths):
    for n, w, points in paths:
        for p, q in itertools.pairwise(points):
            yield n, w, p, q


def stats(paths):
    return (
        round(sum(math.dist(p[:2], q[:2]) for _, _, p, q in edges(paths)), 3),
        sum(p[2] != q[2] for _, _, p, q in edges(paths)),
        len(list(edges(paths))),
    )


# Both file formats receive exactly the same polygon boundaries and paths.
POURS = [
    ("GND", 2, [(0.6, 0.6), (129.4, 0.6), (129.4, 107.4), (0.6, 107.4)]),
    (
        "V12",
        3,
        [
            (0.6, 0.6),
            (29, 0.6),
            (29, 24),
            (7.5, 24),
            (7.5, 66.5),
            (129.4, 66.5),
            (129.4, 107.4),
            (0.6, 107.4),
        ],
    ),
    ("V3V3", 3, [(29.5, 0.6), (129.4, 0.6), (129.4, 66), (8, 66), (8, 24.5), (29.5, 24.5)]),
]


def kicad_board(pos, paths):
    import re

    b = a.board().replace(
        '(31 "B.Cu" signal)', '(1 "In1.Cu" power) (2 "In2.Cu" power) (31 "B.Cu" signal)'
    )

    def move(match):
        name = match[4]
        x, y = pos[name]
        angle = " 180" if name in FLIP and pos is not BASE else ""
        return match[1] + f"(at {x} {y}{angle})" + match[3]

    b = re.sub(r'(\(footprint [^\n]+? )\(at ([^)]+)\)(\n\(property "Reference" "([^"]+)")', move, b)
    # KiCad stores individual pad angles in absolute coordinates.
    lines = b.splitlines()
    rotated = False
    for k, line in enumerate(lines):
        if line.startswith("(footprint "):
            rotated = line.endswith(" 180)")
        elif rotated and line.startswith("(pad "):
            lines[k] = line.replace(") (size", " 180) (size")
    b = "\n".join(lines)
    out = [b.rstrip()[:-1]]
    ids = {n: i for i, n in enumerate(a.NETS, 1)}
    for k, (name, w, p, q) in enumerate(edges(paths)):
        tag = f"(net {ids[name]}) (uuid {a.uid('route' + str(k))})"
        if p[2] == q[2]:
            layer = "B.Cu" if p[2] else "F.Cu"
            out.append(
                f'(segment (start {p[0]} {p[1]}) (end {q[0]} {q[1]}) (width {w}) (layer "{layer}") {tag})'
            )
        else:
            assert tuple(p[:2]) == tuple(q[:2])
            out.append(f'(via (at {p[0]} {p[1]}) (size 0.65) (drill 0.3) (layers "F.Cu" "B.Cu") {tag})')
    for net, l, verts in POURS:
        points = " ".join(f"(xy {x} {y})" for x, y in verts)
        out.append(
            f'(zone (net {ids[net]}) (net_name "{net}") (layer "In{l - 1}.Cu") (uuid {a.uid("plane" + net)}) '
            "(hatch edge 0.5) (connect_pads yes (clearance 0.20)) (min_thickness 0.20) "
            f"(fill yes (thermal_gap 0.3) (thermal_bridge_width 0.4)) (polygon (pts {points})))"
        )
    return "\n".join(out) + "\n)\n"


def save(folder, pos, paths):
    files = a.files(kicad_only=True)
    files["kicad/atlas48.kicad_pcb"] = kicad_board(pos, paths)
    for name, content in files.items():
        path = folder / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8", newline="\n")


# Candidate generation uses rigid groups for the clock, ADC and matched pair.
def pinmap(pos):
    ps = contacts(pos)
    return {r: pin[:2] for n, refs in a.NETS.items() for r, pin in zip(refs, ps[n])}


def mst(p):
    t = [p[0]]
    remaining = p[1:]
    cost = 0.0
    while remaining:
        d, i = min((math.dist(q, r), i) for i, q in enumerate(remaining) for r in t)
        t.append(remaining.pop(i))
        cost += d
    return cost


def bypass(pos):
    pins = pinmap(pos)
    res = {}
    for r, p in a.PARTS.items():
        if "BYPASS_FOR" in p[-1]:
            ic, pin = p[-1]["BYPASS_FOR"].split(".")
            j = a.MODELS[a.PARTS[ic][0]].index(pin) + 1
            res[r] = math.dist(pins[r, 1], pins[ic, j])
    return res


def score(pos):
    ps = contacts(pos)
    cost = sum(
        mst([p[:2] for p in pts]) * (2 if n.startswith("OUT") else 1)
        for n, pts in ps.items()
        if n not in ("GND", "V3V3", "V12")
    )
    return cost + 2 * sum(bypass(pos).values())


def body(r, p):
    x, y = p
    w, h = a.bounds(a.PARTS[r][0])
    w = max(w, 1.65)
    return (
        x - w - 0.12,
        y - h - (0.12 if r in FLIP else 1.12),
        x + w + 0.12,
        y + h + (1.12 if r in FLIP else 0.12),
    )


def overlaps(b, c):
    return b[0] < c[2] and b[2] > c[0] and b[1] < c[3] and b[3] > c[1]


def allowed(r, b):
    x, y, u, v = b
    if x < 1 or y < 1 or u > 129 or v > 107 or overlaps(b, (7, 59, 24, 64)):
        return False
    if r in [f"R{i}" for i in range(11, 15)] + [f"C{i}" for i in range(16, 20)]:
        return x >= 9 and u <= 44 and y >= 37 and v <= 57
    if not r.startswith("J") and overlaps(b, (9, 37, 44, 57)):
        return False
    return all(not overlaps(b, (i - 2.6, j - 2.6, i + 2.6, j + 2.6)) for i, j in a.HOLES)


def placement(seed):
    rng = random.Random(seed)
    p = neighborhoods(rng.randint(68, 72), rng.randint(40, 44))
    rigid = [
        "U1",
        "C8",
        "C9",
        "C10",
        "C11",
        "C12",
        "R4",
        "R5",
        "R6",
        "Y1",
        "C1",
        "C2",
        "C14",
        "U5",
        "C24",
    ]
    boxes = {r: body(r, v) for r, v in p.items()}
    # Keep dedicated escape room between the QFP pads and adjacent passives.
    x, y = p["U1"]
    boxes["U1"] = (x - 6.5, y - 6.5, x + 6.5, y + 6.5)
    groups = [["U4", "C15"], ["U2", "C4", "C5"], ["U3", "C6", "C7"]]
    free = [r for r in p if r not in rigid and not r.startswith("J")]
    groups.extend([[r] for r in free])
    targets = {r: [n for n in a.PARTS[r][4] if n not in ("GND", "V3V3", "V12")] for r in p}
    for span in (5, 3, 1.5):
        rng.shuffle(groups)
        for g in groups:
            ns = {n for r in g for n in targets[r]}
            anchors = pinmap(p)

            def local(dx, dy, ns=ns, anchors=anchors, g=g):
                cost = 0.1 * math.hypot(dx, dy)
                for n in sorted(ns):
                    pts = [
                        (
                            anchors[r, i][0] + (dx if r in g else 0),
                            anchors[r, i][1] + (dy if r in g else 0),
                        )
                        for r, i in a.NETS[n]
                    ]
                    cost += mst(pts) * (2 if n.startswith("OUT") else 1)
                for c, part in a.PARTS.items():
                    if "BYPASS_FOR" not in part[-1]:
                        continue
                    ic, pin = part[-1]["BYPASS_FOR"].split(".")
                    if (ic in g) == (c in g):
                        continue
                    j = a.MODELS[a.PARTS[ic][0]].index(pin) + 1
                    ax, ay = anchors[c, 1]
                    bx, by = anchors[ic, j]
                    s = 1 if c in g else -1
                    cost += 3 * math.hypot(ax - bx + s * dx, ay - by + s * dy)
                return cost

            best = 1e9
            move = None
            for k in range(19):
                dx, dy = (
                    [rng.randint(-int(2 * span), int(2 * span)) * 0.5 for _ in range(2)] if k else [0, 0]
                )
                candidate = {r: (p[r][0] + dx, p[r][1] + dy) for r in g}
                valid = True
                for r, xy in candidate.items():
                    b = body(r, xy)
                    if (
                        not allowed(r, b)
                        or any(overlaps(b, other) for t, other in boxes.items() if t not in g)
                        or (r in ("U2", "C4") and (b[2] > 28.9 or b[3] > 23))
                        or (r in ("U3", "C7") and b[0] < 30)
                        or (r in ("R7", "R8") and b[1] < 12)
                        or (r.startswith("D") and r != "D1" and b[1] < 70)
                        or (r in ("K1", "K2") and abs(xy[0] - BASE[r][0]) > 2)
                        or (r in ("C20", "C21", "C22", "C23") and math.dist(xy, BASE[r]) > 19)
                    ):
                        valid = False
                        break
                if valid:
                    value = local(dx, dy)
                    if value < best:
                        best = value
                        move = candidate
            if move:
                p.update(move)
                for r in g:
                    boxes[r] = body(r, p[r])
    return p


def collisions(p):
    return [(r, t) for r in p for t in p if r < t and overlaps(body(r, p[r]), body(t, p[t]))]


def main():
    import argparse
    import shutil

    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--output", type=Path, default=Path("output/atlas48-four-layer"))
    cli.add_argument(
        "--control", action="store_true", help="Route the original positions and orientations"
    )
    cli.add_argument("--placement-seed", type=int, default=23)
    cli.add_argument("--route-seed", type=int, default=1)
    cli.add_argument("--via-cost", type=int)
    cli.add_argument("--bend", type=int, default=32)
    cli.add_argument("--solver", help="Compiled route.cpp executable")
    cli.add_argument(
        "--kicad", default=shutil.which("kicad-cli") or "C:/Program Files/KiCad/10.0/bin/kicad-cli.exe"
    )
    args = cli.parse_args()
    dest = args.output.resolve()
    if dest == a.ROOT or (dest / "kicad/atlas48.kicad_pcb").exists():
        cli.error("Use a new output directory to preserve existing designs")
    pos = BASE if args.control else placement(args.placement_seed)
    if not args.control and (
        collisions(pos) or any(not allowed(r, body(r, xy)) for r, xy in pos.items())
    ):
        cli.error("Placement violates envelope constraints. Try another placement seed.")
    cost = args.via_cost if args.via_cost is not None else 1030
    if cost <= 0 or args.bend < 0:
        cli.error("Invalid search costs")
    paths, fail = run(pos, args.route_seed, cost, args.bend, [args.solver] if args.solver else None)
    if fail:
        cli.error(str(fail))
    save(dest, pos, paths)
    for command, target in (
        ("sym", "Atlas48.kicad_sym"),
        ("fp", "Atlas48.pretty"),
        ("sch", "atlas48.kicad_sch"),
    ):
        subprocess.run([args.kicad, command, "upgrade", str(dest / "kicad" / target)], check=True)
    report = dest / "drc.json"
    subprocess.run(
        [
            args.kicad,
            "pcb",
            "drc",
            "--refill-zones",
            "--save-board",
            "--schematic-parity",
            "--format",
            "json",
            "-o",
            str(report),
            str(dest / "kicad/atlas48.kicad_pcb"),
        ],
        check=True,
    )
    result = json.loads(report.read_text(encoding="utf8"))
    if any(result[k] for k in ("violations", "unconnected_items", "schematic_parity")):
        cli.error(f"Check {report}")
    length, vias, _ = stats(paths)
    print(f"{length} mm routed, {vias} vias, {sum(bypass(pos).values()):.3f} mm summed bypass distance")


if __name__ == "__main__":
    main()
