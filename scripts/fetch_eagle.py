"""Download and check pinned, unmodified EAGLE test designs from GitHub."""
import argparse
import hashlib
import json
from pathlib import Path
from urllib.parse import quote
import xml.etree.ElementTree as ET

import requests

ROOT = Path(__file__).resolve().parents[1]
FEATHER = dict(id="feather-32u4", repo="adafruit/Adafruit-Feather-32u4-Basic-Proto-PCB",
               commit="42d06b39d8afeb23881364d3a9fabe1cc80b6dd5",
               path="Adafruit Feather 32u4 Basic rev B.brd",
               sha256="ef83aadf8d0598e7b205a50def247c2fb806b8ce3fff1b2f74038c0fd24b4a4f")


def fetch(row, folder):
    file = folder / (row["id"] + ".brd")
    if file.exists():
        raw = file.read_bytes()
    else:
        url = f"https://raw.githubusercontent.com/{row['repo']}/{row['commit']}/{quote(row['path'])}"
        response = requests.get(url, timeout=30)
        response.raise_for_status()
        raw = response.content
    if hashlib.sha256(raw).hexdigest() != row["sha256"]:
        raise ValueError(f"Checksum mismatch for {file}, leaving local files untouched")
    tree = ET.ElementTree(ET.fromstring(raw))
    b = tree.find("drawing/board")
    if b is None or not b.findall("plain/wire[@layer='20']"):
        raise ValueError(f"No board or dimension wires in {file}")
    packages = {(lib.get("name"), pkg.get("name")):
                {pad.get("name") for pad in pkg if pad.tag in ("pad", "smd")}
                for lib in b.findall("libraries/library") for pkg in lib.findall("packages/package")}
    elements = {e.get("name"): packages[e.get("library"), e.get("package")]
                for e in b.findall("elements/element")}
    pads = sum(bool(v) for v in elements.values())
    nets = pins = 0
    for signal in b.findall("signals/signal"):
        refs = {(r.get("element"), r.get("pad")) for r in signal.findall("contactref")}
        for part, pad in refs:
            if pad not in elements.get(part, ()):
                raise ValueError(f"Unresolved {part}.{pad} in {file}")
        nets += len(refs) > 1
        pins += len(refs)
    if not nets or ("nets" in row and (len(elements), pads, nets) !=
                    (row["elements"], row["with_pads"], row["nets"])):
        raise ValueError(f"Unexpected board counts in {file}")
    if not file.exists():
        file.write_bytes(raw)
    print(f"{file.name:22} {pads:3} footprints with pads  {nets:3} multi-pad nets  {pins:4} connections")
    return tree


def smoke(tree):
    """Exercise placement in memory only. Never move copper on the source board."""
    import re
    from compare_placement import eagle_model, Placer
    import anneal

    xml = tree.find("drawing/board")
    b = eagle_model(xml)
    locks = {e.get("name") for e in xml.findall("elements/element") if e.get("locked") == "yes"}
    candidates = [e.name for i, e in b.elements.items() if not e.mirror and e.name not in locks
                  and re.fullmatch(r"[RC][0-9]+", e.name) and len(b.contact_boxes[i]) == 2]
    p = Placer(b, [], .12, .35, only=candidates[:4], grid_step=.05, poured={"GND"})
    centers, rot = anneal.anneal(p, seed=123, steps=3000)
    print(f"  {', '.join(p.only)}    {p.airwire(p.orig):.2f} -> {p.airwire(centers, rot):.2f} mm")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--output", type=Path, default=ROOT / "output/eagle-tests")
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument("--smoke", action="store_true", help="also run in-memory placement tests")
    mode.add_argument("--feather", action="store_true",
                      help="prepare only the original Feather demo input, including an unrouted copy")
    args = ap.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    if args.feather:
        tree = fetch(FEATHER, args.output)
        for signal in tree.findall("drawing/board/signals/signal"):
            seen = set()
            for item in list(signal):
                key = item.get("element"), item.get("pad")
                if item.tag in ("wire", "via") or (item.tag == "contactref" and key in seen):
                    signal.remove(item)
                elif item.tag == "contactref":
                    seen.add(key)
        dest = args.output / "feather-32u4-unrouted.brd"
        raw = ET.tostring(tree.getroot(), encoding="utf-8", xml_declaration=True)
        if dest.exists() and dest.read_bytes() != raw:
            ap.error(f"Refusing to replace a modified {dest}")
        dest.write_bytes(raw)
        print(dest)
        return
    for row in json.loads((ROOT / "examples/eagle-boards.json").read_text(encoding="utf-8")):
        tree = fetch(row, args.output)
        if args.smoke:
            smoke(tree)


if __name__ == "__main__":
    main()
