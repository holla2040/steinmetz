"""Regression gates on the saved KiCad 10 Atlas-48 layout."""

import json
import math
import re
import shutil
import subprocess
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

from scripts.atlas48_route import four as f

CLI = shutil.which("kicad-cli") or "C:/Program Files/KiCad/10.0/bin/kicad-cli.exe"
PCB = (f.OUT / "kicad/atlas48.kicad_pcb").read_text(encoding="utf8")


def field(block, key):
    return re.search(r"\(" + key + r" ([^()]+)\)", block)[1].strip('"')


def blocks(key):
    return [p.split("\n\t)", 1)[0] for p in PCB.split("\n\t(" + key + "\n")[1:]]


class AtlasRoute(unittest.TestCase):
    def test_design_and_placement(self):
        for name, content in f.a.files(kicad_only=True).items():
            saved = (f.OUT / name).read_text(encoding="utf8")
            if name.endswith((".kicad_sch", ".kicad_sym", ".kicad_mod", ".kicad_pcb")):
                self.assertIn('(generator_version "10.0")', saved[:160], name)
            elif name.endswith(".kicad_pro"):
                classes = json.loads(saved)["net_settings"]["classes"]
                for item in json.loads(content)["net_settings"]["classes"]:
                    actual = next(c for c in classes if c["name"] == item["name"])
                    self.assertEqual({k: actual[k] for k in item}, item)
            else:
                self.assertEqual(saved, content)
        p = f.placement(23)
        self.assertFalse(f.collisions(p))
        self.assertLess(sum(f.bypass(p).values()), 54)
        self.assertEqual({r for r in p if f.BASE[r] == p[r]}, {r for r in p if r.startswith("J")})
        for r, xy in p.items():
            self.assertTrue(f.allowed(r, f.body(r, xy)), r)
        actual = {}
        for block in PCB.split("\n\t(footprint ")[1:]:
            ref = re.search(r'\(property "Reference" "([^"]+)"', block)[1]
            actual[ref] = tuple(map(float, field(block, "at").split()[:2]))
        self.assertEqual(actual, p)

    def test_copper(self):
        self.assertEqual(
            {(field(z, "net"), field(z, "layer")) for z in blocks("zone") if "(filled_polygon" in z},
            {("GND", "In1.Cu"), ("V12", "In2.Cu"), ("V3V3", "In2.Cu")},
        )
        length = 0
        for wire in blocks("segment"):
            net = field(wire, "net")
            self.assertGreaterEqual(float(field(wire, "width")), f.widths(net))
            layer = field(wire, "layer")
            self.assertIn(layer, ("F.Cu", "B.Cu"))
            if net in ("DM", "DP", "USB_DM", "USB_DP"):
                self.assertEqual(layer, "F.Cu")
            length += math.dist(*(tuple(map(float, field(wire, k).split())) for k in ("start", "end")))
        holes = blocks("via")
        for via in holes:
            self.assertNotIn(
                field(via, "net"), ("DM", "DP", "USB_DM", "USB_DP", "OUT1", "OUT2", "OUT3", "OUT4")
            )
            self.assertEqual((field(via, "size"), field(via, "drill")), ("0.65", "0.3"))
        self.assertAlmostEqual(length, 2103.494, places=3)
        self.assertLess(length, 2104)
        self.assertLessEqual(len(holes), 104)

    @unittest.skipUnless(Path(CLI).is_file(), "KiCad 10 CLI required")
    def test_native_drc(self):
        if int(subprocess.check_output([CLI, "version"], text=True).split(".")[0]) < 10:
            self.skipTest("KiCad 10 required")
        with tempfile.TemporaryDirectory() as tmp:
            folder = shutil.copytree(f.OUT / "kicad", Path(tmp) / "kicad")
            netlist = folder / "net.xml"
            subprocess.run(
                [
                    CLI,
                    "sch",
                    "export",
                    "netlist",
                    "--format",
                    "kicadxml",
                    "-o",
                    str(netlist),
                    str(folder / "atlas48.kicad_sch"),
                ],
                check=True,
            )
            xml = ET.parse(netlist)
            self.assertEqual(
                {
                    n.get("name"): {(x.get("ref"), int(x.get("pin"))) for x in n.findall("node")}
                    for n in xml.findall("nets/net")
                },
                {n: set(v) for n, v in f.a.NETS.items()},
            )
            for part in xml.findall("components/comp"):
                fields = {tag.get("name"): tag.text for tag in part.findall("fields/field")}
                for key, value in f.a.PARTS[part.get("ref")][-1].items():
                    self.assertEqual(fields[key], value)
            report = folder / "drc.json"
            subprocess.run(
                [
                    CLI,
                    "pcb",
                    "drc",
                    "--refill-zones",
                    "--schematic-parity",
                    "--format",
                    "json",
                    "-o",
                    str(report),
                    str(folder / "atlas48.kicad_pcb"),
                ],
                check=True,
            )
            results = json.loads(report.read_text(encoding="utf8"))
            for key in ("violations", "unconnected_items", "schematic_parity"):
                self.assertEqual(results[key], [])
