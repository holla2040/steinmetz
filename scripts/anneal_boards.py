"""Placement trials on the ten pinned designs and the native Atlas-48 model."""
from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor, as_completed
import csv
import json
import math
from pathlib import Path
import time
import xml.etree.ElementTree as ET

if __package__:
    from .compare_placement import Placer, eagle_model
    from .fetch_eagle import ROOT, fetch
else:
    from compare_placement import Placer, eagle_model
    from fetch_eagle import ROOT, fetch

from board import ContactBox
import anneal
import strategies

# Reviewed mechanical references for the revisions in examples/eagle-boards.json.
# Single electrical test points and solder jumpers are free. Keep programming
# connectors, fixtures and fiducials at their original registration.
FIXTURES = {
    "pca9685": ("PCA9685 Servo Driver", "J1 JP1 JP2 JP3 JP4 JP5 JP6 U$47 U$48 U$49 U$50 FID1 FID2"),
    "metro328": ("METRO 328", "ICSP AD IOH IOL POWER JP1 X2 X3 RESET SW2 FD1 FD2 FD3"),
    "bno055": ("BNO055 IMU", "JP2 JP3 CONN3 CONN4 U$45 U$46 U$48 U$49 FID3 FID4"),
    "feather-rp2040": ("Feather RP2040", "SW1 SW2 X1 X2 X6 JP1 JP3 CONN1 U$31 U$32 U$34 U$35"),
    "powerboost": ("PowerBoost 500C", "B1 X1 X2 CN1 JP1 JP2 U$10 U$12 FID2 FID3"),
    "motor-shield": ("Motor Shield V2", "J1 J2 PWR MPOWER SERPWR D0-7 SERVO1 SERVO2 JP1 JP2 JP3 JP4 CN1 U$1 SW1 U$2 U$3 U$4"),
    "max31865": ("MAX31865 RTD", "X1 X2 JP1 FID1 FID2 U$18 U$19"),
    "joystick": ("Qwiic Joystick", "J1 J2 J4 J6 S1 JP1 JP2 JP3 JP6 H1 H2 H3 H4 H5 H6"),
    "openlog": ("Qwiic OpenLog", "J1 J2 J3 J4 J5 J6 FID1 FID2 FID3 FID4 JP3 JP4"),
    "gps-rtk2": ("GPS-RTK2", "J1 J2 J3 J4 J5 J6 J7 E1 E2 JP21 JP61 JP71 JP81 JP31 JP41 JP91 JP101"),
}
SEEDS = (123, 77, 7, 2040, 42, 21)
MANIFEST = json.loads((ROOT / "examples/eagle-boards.json").read_text(encoding="utf-8"))


def bounds(points):
    x, y = zip(*points)
    return min(x), min(y), max(x), max(y)


def body_box(b, i, pkg):
    """Combine pad envelope with package documentation, ignoring labels."""
    x, y, u, v = b.placement_bbox(i)
    points = [(x, y), (u, v)]
    sign = -1 if b.elements[i].mirror else 1
    for item in pkg:
        # Some packages extend pad copper with short strokes, e.g. OpenLog Q1.
        if item.tag == "wire" and item.get("layer") == "1":
            r = float(item.get("width"))/2 + .08
            for k in ("1", "2"):
                for d in (-r, r):
                    points.append((sign*float(item.get("x"+k))+d, float(item.get("y"+k))+d))
        if item.get("layer") not in ("21", "51", "39"):
            continue
        if item.tag in ("wire", "rectangle"):
            for k in ("1", "2"):
                points.append((sign*float(item.get("x"+k)), float(item.get("y"+k))))
        elif item.tag == "circle":
            r = float(item.get("radius"))
            if r > .5:
                for d in (-r, r):
                    points.append((sign*float(item.get("x"))+d, float(item.get("y"))+d))
    return bounds(points)


def pad_rects(b, i):
    return [(q.x1, q.y1, q.x2, q.y2) for q in b.contact_boxes[i]]


def placed_rect(e, box):
    x, y, u, v = box
    return bounds((e.x+a, e.y+b) for dx in (x, u) for dy in (y, v)
                  for a, b in [Placer._rot(dx, dy, e.angle)])


def header_groups(e, pads):
    # The shield's Arduino footprint is a perimeter, not one solid obstacle.
    if e.name != "U$1" or len(pads) != 38:
        return pads
    rows = [[], [], []]
    for x, y, u, v in pads:
        rows[0 if y < 10 else 1 if y > 40 else 2].extend([(x, y), (u, v)])
    return [bounds(r) for r in rows]


class FixturePlacer(Placer):
    """Side-aware boxes. Every hole and through contact blocks both faces."""

    def configure(self, masks, static):
        self.peers = {i: [j for j in self.movable if j != i and masks[i] & masks[j]]
                      for i in self.movable}
        self.fixed = {i: [box for mask, box in static if masks[i] & mask] for i in self.movable}

    def overlap_area(self, boxes, changed):
        gap = self.clearance
        total = 0.
        for i in changed:
            a = boxes[i]
            for j in self.peers[i]:
                if j < i or j not in changed:
                    total += anneal._overlap(a, boxes[j], gap)
            for other in self.fixed[i]:
                total += anneal._overlap(a, other, gap)
        return total

    def _fits(self, eid, c, placed, rotations=None):
        # Match the solver's sub-nanometre tolerance at an exact grid boundary.
        x, y, u, v = self._bbox(eid, c, rotations)
        a, b, d, e = self.b.outline
        if not self._on_grid(c) or min(x-a, y-b, d-u, e-v) < self.margin-1e-9:
            return False
        boxes = {i: self._bbox(i, placed[i], rotations) for i in self.peers[eid]}
        boxes[eid] = self._bbox(eid, c, rotations)
        return self.overlap_area(boxes, {eid}) == 0


def design(key, tree):
    xml = tree.find("drawing/board")
    b = eagle_model(xml)
    title, locked = FIXTURES[key]
    locks = set(locked.split())
    els = {el.get("name"): el for el in xml.findall("elements/element")}
    locks.update(n for n, el in els.items() if el.get("locked") == "yes")
    if not locks <= els.keys():
        raise ValueError(f"Unresolved mechanical refs in {key}: {locks - els.keys()}")
    packages = {(lib.get("name"), pkg.get("name")): pkg
                for lib in xml.findall("libraries/library") for pkg in lib.findall("packages/package")}
    holes = [(float(h.get("x")), float(h.get("y")), float(h.get("drill"))/2)
             for h in xml.findall("plain/hole")]
    static, masks, parts = [], {}, []
    refs = b.by_name()
    for name, el in els.items():
        pkg = packages[el.get("library"), el.get("package")]
        if pkg.find("hole") is not None:
            if name not in locks:
                raise ValueError(f"Review drilled fixture {name}")
            for h in pkg.findall("hole"):
                dx, dy = Placer._rot(float(h.get("x")), float(h.get("y")),
                                     float(el.get("rot", "R0").split("R")[-1]))
                if "M" in el.get("rot", ""):
                    dx = -dx
                holes.append((float(el.get("x"))+dx, float(el.get("y"))+dy, float(h.get("drill"))/2))
        if name not in refs:
            continue
        e = refs[name]
        i = e.object_id
        side = 2 if e.mirror else 1
        through = pkg.find("pad") is not None
        masks[i] = 3 if through else side
        pads = pad_rects(b, i)
        box = body_box(b, i, pkg)
        b.exclude_boxes[i] = [ContactBox(*box)]
        distributed = pkg.get("name") == "ARDUINOR3_ICSP"
        if name in locks:
            if not distributed:
                static.append((side, placed_rect(e, box)))
            if through:
                for r in header_groups(e, pads):
                    static.append((3 if distributed else 3-side, placed_rect(e, r)))
        parts.append(dict(name=name, package=el.get("package"), locked=name in locks,
                          bbox=box, angle=e.angle, x=e.x, y=e.y, pads=pads,
                          bottom=e.mirror, through=through, distributed=distributed))
    for x, y, drill in holes:
        r = drill + .35
        static.append((3, (x-r, y-r, x+r, y+r)))
    # Only the Motor Shield has a plain restrict polygon, a bottom-side rectangle.
    for poly in xml.findall("plain/polygon[@layer='42']"):
        static.append((2, bounds([(float(q.get("x")), float(q.get("y"))) for q in poly])))
    # Exclude the Arduino notches beyond the main rectangular region.
    if key in ("metro328", "motor-shield"):
        static.extend([(3, (66.04, 0, 68.58, 53.34)), (3, (64.516, 51.816, 66.04, 53.34))])
        if key == "metro328":
            static.append((3, (0, 15.494, 1.27, 21.209)))
    p = FixturePlacer(b, [], .12, .35, only=["*"], locked=locks, grid_step=.05,
                      include_nets=["*"], poured={"GND"})
    p.ignore = {sid for sid, signal in b.signals.items() if signal == "GND"}
    p.configure(masks, static)
    ids = {i: k for k, i in enumerate(b.elements)}
    nets = [[[ids[q.element_id], round(q.x-p.orig[q.element_id][0], 6),
              round(q.y-p.orig[q.element_id][1], 6)] for q in pins]
            for sid, pins in p.net_pads.items() if sid not in p.ignore and len(pins) > 1]
    outline = [[float(w.get(k, 0)) for k in ("x1", "y1", "x2", "y2", "curve")]
               for w in xml.findall("plain/wire[@layer='20']")]
    return p, dict(key=key, title=title, locks=sorted(locks), parts=parts, holes=holes,
                   outline=outline, bounds=b.outline, nets=nets, original=p.airwire(p.orig),
                   movable=len(p.movable), gap=p.clearance, restrict=[])


def atlas_design():
    """Build a placement model directly from the shared Atlas-48 design data."""
    if __package__:
        from . import atlas48 as a
    else:
        import atlas48 as a
    from board import Board, Element, Pad

    signals = dict(enumerate(a.NETS, 1))
    ids = {name: sid for sid, name in signals.items()}
    b = Board({}, {}, signals, [], {}, {}, (0, 0, 130, 108))
    holes = [(x, 108-y, 1.6) for x, y in a.HOLES]
    restrict = [(7, 44, 24, 49)]
    static = [(3, restrict[0])] + [(3, (x-2.6, y-2.6, x+2.6, y+2.6)) for x,y,_ in holes]
    parts, locks, masks, targets = [], [], {}, []
    filters = {f"R{i}" for i in range(11, 15)} | {f"C{i}" for i in range(16, 20)}
    for i, (name, (model, value, (x, top), _, nets, attrs)) in enumerate(a.PARTS.items(), 1):
        y = 108-top
        e = b.elements[i] = Element(i, name, x, y, 0, i, value)
        b.packages[i] = {"name": model}
        w, h = a.bounds(model)
        box = (-w, -h, w, h)
        b.exclude_boxes[i] = [ContactBox(*box)]
        contacts = b.contact_boxes[i] = []
        pads = list(a.pads(model))
        for net, (dx, dy, width, height, _) in zip(nets, pads, strict=True):
            b.pads.append(Pad(i, ids[net], x+dx, y-dy))
            contacts.append(ContactBox(dx-width/2, -dy-height/2, dx+width/2, -dy+height/2))
        locked = name.startswith("J")
        if locked:
            locks.append(name)
            static.append((3, placed_rect(e, box)))
        if "BYPASS_FOR" in attrs:
            targets.append(name+"="+attrs["BYPASS_FOR"].split(".")[0])
        masks[i] = 1
        parts.append(dict(name=name, package=model, locked=locked, bbox=box, angle=0, x=x, y=y,
                          pads=pad_rects(b, i), bottom=False, through=any(p[-1] for p in pads), distributed=False))
    p = FixturePlacer(b, [], .12, .35, only=["*"], locked=locks, grid_step=.05,
                      include_nets=["*"], poured={"GND"})
    p.ignore = {ids["GND"]}
    p.configure(masks, static)
    # Reserve the input region for the eight RC filter components.
    analog = (9,51,44,71)
    outside = [(0,0,9,108),(44,0,130,108),(9,0,44,51),(9,71,44,108)]
    for i in p.movable:
        p.fixed[i].extend(outside if b.elements[i].name in filters else [analog])
    p.targets = anneal.pairs(p, targets)
    nets = [[[q.element_id-1, round(q.x-p.orig[q.element_id][0],6),
              round(q.y-p.orig[q.element_id][1],6)] for q in pins]
            for sid,pins in p.net_pads.items() if sid not in p.ignore and len(pins)>1]
    outline = [[0,0,130,0,0],[130,0,130,108,0],[130,108,0,108,0],[0,108,0,0,0]]
    return p, dict(key="atlas48", title="Atlas-48", locks=locks, parts=parts, holes=holes,
                   outline=outline, bounds=b.outline, nets=nets, original=p.airwire(p.orig),
                   movable=len(p.movable), gap=p.clearance, restrict=restrict, analog=analog)


def run(key, source, folder, seed, steps, send=None, *, offboard=True, model=None):
    p, data = model() if model else atlas_design() if key == "atlas48" else design(key, ET.parse(source))
    frames = []

    def capture(f):
        frames.append(dict(step=f.step, temp=round(f.temperature, 5), wire=round(f.wire, 5),
                           overlap=round(f.overlap, 6), accepted=f.accepted, phase=f.phase,
                           poses=[[*f.centers[i], f.rotations.get(i, 0.)] for i in p.orig]))

        if send:
            send(frames[-1])

    t = time.monotonic()
    result = dict(key=key, seed=seed, steps=steps, offboard=offboard, movable=data["movable"],
                  fixed=len(data["locks"]), original=data["original"])
    try:
        xy, rot = anneal.anneal(p, steps=steps, seed=seed, observe=capture, targets=getattr(p, "targets", None),
                                overlap_area=p.overlap_area, offboard=offboard)
    except ValueError as exc:
        if send:
            raise
        return dict(result, error=str(exc), overlap=frames[-1]["overlap"] if frames else None)
    moved = sum(math.dist(xy[i], p.orig[i]) > 1e-6 or rot[i] != 0 for i in p.movable)
    result.update(final=p.airwire(xy, rot), accepted=frames[-1]["accepted"], moved=moved,
                  overlap=frames[-1]["overlap"], seconds=round(time.monotonic()-t, 2))
    if send:
        return result
    path = folder / f"{key}-{seed}.json"
    path.write_text(json.dumps(dict(**data, **{k: result[k] for k in ("seed", "steps", "moved")},
                                    frames=frames), separators=(",", ":")), encoding="utf-8")
    return result


def unrouted(tree):
    for signal in tree.findall("drawing/board/signals/signal"):
        seen = set()
        for item in list(signal):
            key = item.get("element"), item.get("pad")
            if item.tag in ("wire", "via") or (item.tag == "contactref" and key in seen):
                signal.remove(item)
            elif item.tag == "contactref":
                seen.add(key)
    return tree


def export(key, source, folder, data):
    """Check fixed poses across the run, then round trip a distinct unrouted copy."""
    tree = unrouted(ET.parse(source))
    baseline = folder / f"{key}-input.brd"
    output = folder / f"{key}-placed.brd"
    if source.resolve() in (baseline.resolve(), output.resolve()):
        raise ValueError("Refusing to overwrite a source file")
    tree.write(baseline, encoding="utf-8", xml_declaration=True)
    els = {el.get("name"): el for el in tree.findall("drawing/board/elements/element")}
    for name in data["locks"]:
        els[name].set("locked", "yes")
    last = data["frames"][-1]
    if last["phase"] != "Best legal":
        raise ValueError("Incomplete search")
    for i, part in enumerate(data["parts"]):
        name = part["name"]
        el = els[name]
        if name in data["locks"]:
            if any(f["poses"][i] != [part["x"], part["y"], 0] for f in data["frames"]):
                raise ValueError(f"{name} moved while locked")
            continue
        x, y, a = last["poses"][i]
        if a:
            if part["bottom"]:
                raise ValueError("Unexpected rotation on bottom face")
            el.set("rot", f'R{(part["angle"]+a)%360:g}')
        el.attrib.update(x=str(x), y=str(y))
    raw = ET.tostring(tree.getroot(), encoding="utf-8", xml_declaration=True)
    p, info = design(key, ET.ElementTree(ET.fromstring(raw)))
    strategies.validate(p, p.orig, {})
    if abs(info["original"]-last["wire"]) > .001:
        raise ValueError(f"{key} exported geometry does not reproduce airwire length")
    output.write_bytes(raw)


def report(folder, runs, *, replay=False):
    results = []
    for key in dict.fromkeys(r["key"] for r in runs):
        ok = [r for r in runs if r["key"] == key and "final" in r]
        if not ok:
            raise ValueError(f"No checked result for {key}")
        ok.sort(key=lambda r: (r["final"], r["seed"]))
        best = ok[0]
        source = ROOT / "output/eagle-tests" / (key+".brd")
        data = json.loads((folder / f"{key}-{best['seed']}.json").read_text())
        if key == "atlas48":
            if data["frames"][-1]["phase"] != "Best legal":
                raise ValueError("Incomplete Atlas-48 search")
        elif not replay:
            export(key, source, folder, data)
        results.append(dict(**best, improvement=round(100*(1-best["final"]/best["original"]), 2),
                            successes=len(ok), worst=max(x["final"] for x in ok)))
    for name, rows in (("comparison", results), ("trials", runs)):
        fields = list(dict.fromkeys(k for row in rows for k in row))
        with (folder / (name+".csv")).open("w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=fields)
            writer.writeheader()
            writer.writerows(rows)
    return results

def fusion_stats(folder, key, state):
    path = folder / f"{key}-{state}.fusion.json"
    if not path.exists():
        return None
    d = json.loads(path.read_text())
    if d["differences"]:
        raise ValueError(f"Fusion pose mismatch for {key}")
    wires = d["live"]["airwires"]
    return dict(signal=round(sum(w["length"] for w in wires if w["signal"] != "GND"), 2),
                total=round(sum(w["length"] for w in wires), 2), count=len(wires),
                drc=len(d["check"]["active"]))


def gallery(folder, runs, results):
    boards = []
    fusion = []
    for r in results:
        key = r["key"]
        trials = sorted((x for x in runs if x["key"] == key), key=lambda x: (x.get("final", math.inf), x["seed"]))
        saved, failed = [], []
        for tr in trials:
            seed = tr["seed"]
            if "error" in tr:
                failed.append(seed)
                continue
            record = json.loads((folder / f"{key}-{seed}.json").read_text())
            saved.append(dict(seed=seed, frames=record.pop("frames")))
            if len(saved) == 1:
                board = record
        board.update(runs=saved, failed=failed)
        pair = [fusion_stats(folder, key, state) for state in ("input", "placed")]
        if all(pair):
            board["fusion"] = pair
            for label, metrics in zip(("input", str(r["seed"])), pair):
                fusion.append(dict(key=key, seed=label, **metrics))
            for alt in folder.glob("alternates-*"):
                result = fusion_stats(alt, key, "placed")
                if result:
                    seed = int(alt.name.split("-")[-1])
                    fusion.append(dict(key=key, seed=str(seed), **result))
                    for run_data in saved:
                        if run_data["seed"] == seed:
                            run_data["fusion"] = result
            saved[0]["fusion"] = pair[1]
        boards.append(board)
    if fusion:
        with (folder / "fusion.csv").open("w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=list(fusion[0]))
            writer.writeheader()
            writer.writerows(fusion)
    template = Path(__file__).with_name("anneal_view.html").read_text(encoding="utf-8")
    packed = json.dumps(dict(boards=boards), separators=(",", ":")).replace("<", "\\u003c")
    page = template.replace("/*PLACEMENT_DATA*/", packed).encode()
    (folder / "index.html").write_bytes(page)
    return page


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--output", type=Path, default=ROOT / "output/annealing-offboard")
    ap.add_argument("--from-original", action="store_true", help="start from initial component positions")
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--serve", action="store_true")
    ap.add_argument("--replay", action="store_true", help="reuse saved trials and any local Fusion measurements")
    ap.add_argument("--host", default="127.0.0.1", help="Bind address for the demo and live solver")
    ap.add_argument("--port", type=int, default=8166)
    args = ap.parse_args()
    folder = args.output
    folder.mkdir(exist_ok=True, parents=True)
    inputs = ROOT / "output/eagle-tests"
    inputs.mkdir(exist_ok=True, parents=True)
    if not args.replay:
        for row in MANIFEST:
            fetch(row, inputs)
    if args.replay:
        runs = json.loads((folder / "runs.json").read_text())
    else:
        if any(folder.glob("*.fusion.json")) or any(folder.glob("*-placed.brd")):
            ap.error("Use --replay for measured results or --output to run a fresh comparison elsewhere")
        runs = []
        with ProcessPoolExecutor(max_workers=args.workers) as pool:
            tasks = [pool.submit(run, key, inputs / (key+".brd"), folder, seed, 40000,
                                 offboard=not args.from_original)
                     for seed in SEEDS for key in FIXTURES]
            for future in as_completed(tasks):
                row = future.result()
                print(row, flush=True)
                runs.append(row)
        runs.sort(key=lambda r: (list(FIXTURES).index(r["key"]), SEEDS.index(r["seed"])))
        (folder / "runs.json").write_text(json.dumps(runs, indent=2))
    # Keep the original ten-board routing benchmark intact. Older gallery
    # caches need only the extra six native Atlas trials on first replay.
    cache = folder / "atlas48-trials.json"
    offboard = runs[0].get("offboard", False)
    if args.replay and cache.exists():
        atlas = json.loads(cache.read_text())
        if any(r["offboard"] != offboard for r in atlas):
            ap.error("Atlas-48 start mode does not match the gallery")
    else:
        with ProcessPoolExecutor(max_workers=args.workers) as pool:
            jobs = [pool.submit(run, "atlas48", None, folder, seed, 40000, offboard=offboard)
                    for seed in SEEDS]
            atlas = [job.result() for job in jobs]
        cache.write_text(json.dumps(atlas, indent=2))
    runs.extend(atlas)
    results = report(folder, runs, replay=args.replay)
    page = gallery(folder, runs, results)
    print(folder / "index.html")
    if args.serve:
        if __package__:
            from .anneal_feather import serve
        else:
            from anneal_feather import serve

        def stream(key, seed, send):
            if key not in FIXTURES and key != "atlas48":
                raise ValueError("Unknown board")
            run(key, inputs / (key+".brd"), folder, seed, 40000, send, offboard=runs[0].get("offboard", False))

        serve(page, args.port, stream, host=args.host)


if __name__ == "__main__":
    main()
