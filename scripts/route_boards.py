"""Run paired Fusion AUTO trials on the unrouted exports from anneal_boards.

Without --fusion, validate and summarize completed scratch trials offline.
"""
import argparse
from collections import Counter
import csv
import json
import math
from pathlib import Path
import re
import time
import xml.etree.ElementTree as ET

import boardapi
from bridge import FusionBridge
import drc

if __package__:
    from .anneal_boards import FIXTURES
else:
    from anneal_boards import FIXTURES


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def write(path, data):
    with path.open("x", encoding="utf-8") as f:
        json.dump(data, f, indent=2)


def router_stats(report):
    final = re.search(r"Final\s*:\s*([\d.]+)%\s+finished", report)
    setup = re.search(r"RoutingGrid:\s*(.*?)\s+Layers:\s*(\d+)", report)
    passes = re.search(r"Passname\s*:\s*(.+)", report)
    if not (final and setup and passes):
        raise ValueError("Incomplete Fusion job report")
    return dict(grid=setup[1], layers=int(setup[2]), reported_pct=float(final[1]),
                passes=" ".join(passes[1].split()))


def wire_length(w):
    chord = math.hypot(float(w.get("x2")) - float(w.get("x1")),
                       float(w.get("y2")) - float(w.get("y1")))
    half = math.radians(float(w.get("curve", 0))) / 2
    return chord * half / math.sin(half) if half else chord


def check_import(board, live):
    expected = {s.get("name"): len(s.findall("contactref")) for s in board.findall("signals/signal")}
    if expected != {n: s["contacts"] for n, s in live["signals"].items()}:
        raise ValueError("Import changed signal contact counts")
    if len(board.findall("elements/element")) != len(live["elements"]):
        raise ValueError("Import changed component count")
    for el in board.findall("elements/element"):
        e = live["elements"][el.get("name")]
        rot = el.get("rot", "R0")
        if (any(abs(e[k] - float(el.get(k))) > .0001 for k in ("x", "y"))
                or (el.get("locked") == "yes") != e["locked"]
                or ("M" in rot) != e["mirror"]
                or abs((float(rot.split("R")[-1]) - e["angle"] + 180) % 360 - 180) > .001):
            raise ValueError(f"Import moved or changed {el.get('name')}")
    if any(s["wires"] or s["vias"] for s in live["signals"].values()):
        raise ValueError("Expected an unrouted board")


def measure(bridge, ident):
    # Use the text interpreter for both commands. The preview command API
    # raised an undo.cpp IsRecording() dialog after AUTO on 2707.1.38.
    bridge.run_json("""def run(_context):
    _emit(dict(result=_app.executeTextCommand('Electron.run "RATSNEST;"')))
""", ident)
    check = drc.check(bridge, expect_doc=ident)
    live = boardapi.read_live(bridge, ident)
    if not check["checked"] or check["airwires"] != len(live["airwires"]):
        raise ValueError("Unverified connectivity")
    return dict(live=live, check=check)


def capture(bridge, ident, path):
    result = bridge.run_json("""def run(_context):
    board = _board()
    em = board.exportManager
    mm = {s.name: _mm(sum(w.length for w in _items(s.wires)
                          if w.isValid and 1 <= w.layer <= 16))
          for s in _items(board.signals)}
    _emit(dict(version=_app.version, wire_mm=mm,
               exported=em.execute(em.createEagleBrdExportOptions(%r))))
""" % str(path.resolve()), ident)
    if not result["exported"] or not path.exists():
        raise RuntimeError("Failed to export the scratch board")
    return result


def prepared(source):
    tree = ET.parse(source)
    board = tree.find("drawing/board")
    for grid in board.findall("autorouter/pass[@name='Default']/param[@name='RoutingGrid']"):
        grid.set("value", "5mil")
    return ET.tostring(tree.getroot(), encoding="utf-8", xml_declaration=True)


def route(bridge, source, dest):
    """Import a new scratch file. Close only this document, after verification."""
    if any(dest.parent.glob(dest.name + ".*")):
        raise FileExistsError(f"Existing trial for {dest.name}. Use a fresh output directory.")
    path = dest.with_suffix(".brd")
    contents = prepared(source)
    board = ET.fromstring(contents).find("drawing/board")
    with path.open("xb") as f:
        f.write(contents)
    ident = bridge.run_json("""def run(_context):
    if _app.documents.count:
        raise RuntimeError("Start with no documents open")
    im = _app.importManager
    doc = im.importToNewDocument(im.createElectronicsImportOptions(%r))
    if (doc and not doc.isSaved and _app.documents.count == 1
            and doc.creationId == _app.activeDocument.creationId):
        _emit(_identity())
""" % str(path.resolve()))
    if not ident["creation"] or ident["file"]:
        raise RuntimeError("Unexpected document")
    write(dest.with_suffix(".id.json"), ident)
    before = measure(bridge, ident)
    check_import(board, before["live"])
    write(dest.with_suffix(".before.json"), before)
    print(f"{dest.name} running AUTO", flush=True)
    if dest.name.startswith("gps-rtk2-"):
        print("Watch Fusion for the layers 2 and 15 warning. This fixture routes on the outer "
              "layers only and keeps its inner ground pours.", flush=True)
    response = bridge.run_json("""def run(_context):
    _emit(dict(result=_app.executeTextCommand('Electron.run "AUTO;"')))
""", ident)
    write(dest.with_suffix(".auto.json"), response)
    pro = dest.with_suffix(".pro")
    deadline = time.monotonic() + bridge.timeout
    while not pro.exists() or "finished" not in pro.read_text(errors="replace"):
        if time.monotonic() > deadline:
            raise TimeoutError(f"No final report for {dest.name}")
        time.sleep(2)
    capture(bridge, ident, dest.with_suffix(".raw.brd"))
    after = measure(bridge, ident)
    after["geometry"] = capture(bridge, ident, dest.with_suffix(".routed.brd"))
    after["summary"] = verify(dest, before, after)
    write(dest.with_suffix(".after.json"), after)
    print(after["summary"], flush=True)
    if not bridge.run_json("""def run(_context):
    doc = _app.activeDocument
    if doc.isSaved or _app.documents.count != 1:
        raise RuntimeError("Unexpected document")
    _emit(doc.close(False))
""", ident):
        raise RuntimeError("Could not close the scratch board")


def verify(dest, before, after):
    stats = router_stats(dest.with_suffix(".pro").read_text(errors="replace"))
    live = after["live"]
    signals = live["signals"]
    board = ET.parse(dest.with_suffix(".brd")).find("drawing/board")
    check_import(board, before["live"])
    if live["elements"] != before["live"]["elements"]:
        raise ValueError(f"Changed placement during routing on {dest.name}")
    for snapshot in (before, after):
        check = snapshot["check"]
        if not check["checked"] or check["airwires"] != len(snapshot["live"]["airwires"]):
            raise ValueError(f"DRC disagrees with connectivity on {dest.name}")
    xml = ET.parse(dest.with_suffix(".routed.brd"))
    wires = after["geometry"]["wire_mm"]
    exported = xml.findall("drawing/board/signals/signal")
    if (set(signals) != {s.get("name") for s in exported} or set(signals) != set(wires)
            or set(signals) != set(before["live"]["signals"])):
        raise ValueError(f"Signal list changed on {dest.name}")
    for signal in exported:
        name = signal.get("name")
        mm = sum(wire_length(w) for w in signal.findall("wire") if 1 <= int(w.get("layer")) <= 16)
        if (abs(mm - wires[name]) > .05 or len(signal.findall("via")) != signals[name]["vias"]
                or signals[name]["contacts"] != before["live"]["signals"][name]["contacts"]):
            raise ValueError(f"Copper or connectivity mismatch on {dest.name}, {name}")
    if not sum(wires.values()):
        raise ValueError("No routed copper")
    opens = Counter(a["signal"] for a in live["airwires"])
    errors = after["check"]["active"]
    baseline = before["check"]["active"]

    def error_count(entries):
        return sum(e["type"] == boardapi.ERR_ERROR for e in entries)

    return dict(label=dest.name, trace_mm=round(sum(wires.values()), 4),
                vias=sum(s["vias"] for s in signals.values()), open_nets=len(opens),
                airwires=len(live["airwires"]),
                airwire_mm=round(sum(a["length"] for a in live["airwires"]), 4),
                drc=error_count(errors), before_drc=error_count(baseline),
                new_drc=error_count(drc.new_errors(baseline, errors)),
                warnings=sum(e["type"] == boardapi.ERR_WARNING for e in errors),
                open_signals=" ".join(sorted(opens)), **stats)


def paired(a, b):
    """Compare only multi-contact signals completely connected in both runs."""
    def contacts(d):
        return {n: s["contacts"] for n, s in d["live"]["signals"].items()}

    if contacts(a) != contacts(b):
        raise ValueError("Different netlists")
    opens = {x["signal"] for d in (a, b) for x in d["live"]["airwires"]}
    shared = sorted(n for n, count in contacts(a).items() if count >= 2 and n not in opens)
    for d in (a, b):
        yield dict(shared_nets=len(shared),
                   shared_mm=round(sum(d["geometry"]["wire_mm"][n] for n in shared), 4),
                   shared_vias=sum(d["live"]["signals"][n]["vias"] for n in shared))


def summarize(folder):
    rows = []
    for key in FIXTURES:
        pair = []
        results = []
        for mode in ("input", "placed"):
            dest = folder / f"{key}-{mode}"
            path = dest.with_suffix(".after.json")
            if path.exists():
                after = load(path)
                row = verify(dest, load(dest.with_suffix(".before.json")), after)
                pair.append(row)
                results.append(after)
        if len(pair) != 2:
            continue
        boards = [ET.parse(folder / (row["label"] + ".brd")).find("drawing/board") for row in pair]
        for section in ("signals", "autorouter", "designrules"):
            if ET.tostring(boards[0].find(section)) != ET.tostring(boards[1].find(section)):
                raise ValueError(f"Different {section} for {key}")
        # AUTO can choose a different winning job for the two layouts.
        same = all(pair[0][k] == pair[1][k] for k in ("grid", "layers", "passes"))
        for row, extra in zip(pair, paired(*results)):
            rows.append(dict(row, same_job_settings=same, **extra))
    if rows:
        with (folder / "comparison.csv").open("w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=rows[0])
            writer.writeheader()
            writer.writerows(rows)
    print(f"Verified {len(rows) // 2} complete pairs in {folder}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=Path("output/annealing-offboard"))
    parser.add_argument("--output", type=Path, default=Path("output/routing-offboard/electron"))
    parser.add_argument("--fusion", action="store_true", help="Run missing trials in Fusion")
    parser.add_argument("--boards", nargs="+", choices=list(FIXTURES), default=list(FIXTURES))
    args = parser.parse_args()
    if args.fusion:
        if args.output.resolve() == args.input.resolve():
            parser.error("Choose a separate scratch directory")
        args.output.mkdir(parents=True, exist_ok=True)
        bridge = FusionBridge().connect()
        bridge.timeout = 1800
        for key in args.boards:
            for mode in ("input", "placed"):
                dest = args.output / f"{key}-{mode}"
                source = args.input / (dest.name + ".brd")
                if not dest.with_suffix(".after.json").exists():
                    route(bridge, source, dest)
                elif dest.with_suffix(".brd").read_bytes().replace(b"\r\n", b"\n") != prepared(source):
                    raise ValueError(f"Stale trial for {dest.name}. Use a fresh output directory.")
            summarize(args.output)
    else:
        summarize(args.output)


if __name__ == "__main__":
    main()
