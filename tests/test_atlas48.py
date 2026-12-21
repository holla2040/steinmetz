"""Atlas-48 design invariants plus optional native KiCad validation."""

import json
import re
import shutil
import subprocess
import tempfile
import unittest
import xml.etree.ElementTree as ET
from collections import Counter
from decimal import Decimal
from pathlib import Path

from scripts import atlas48 as a
from scripts.compare_placement import eagle_model

CLI = shutil.which("kicad-cli")
if not CLI and Path("C:/Program Files/KiCad/10.0/bin/kicad-cli.exe").is_file():
    CLI = "C:/Program Files/KiCad/10.0/bin/kicad-cli.exe"


def attributes(el):
    return {v.get("name"): v.get("value") for v in el.findall("attribute")}


class Atlas48(unittest.TestCase):
    def test_both_editions_current(self):
        for name, expected in a.files().items():
            with self.subTest(name=name):
                self.assertEqual(
                    (a.ROOT / name).read_text(encoding="utf-8"),
                    expected,
                    "Regenerate both projects with python scripts/atlas48.py",
                )

    def test_schematic_through_package_to_board(self):
        src = ET.parse(a.ROOT / "eagle/atlas48.sch").find("drawing/schematic")
        pcb = ET.parse(a.ROOT / "eagle/atlas48.brd").find("drawing/board")
        parts = {p.get("name"): p for p in src.findall("parts/part")}
        self.assertEqual(set(parts), set(a.PARTS))
        mapping = {
            d.get("name"): {c.get("pin"): int(c.get("pad")) for c in d.iter("connect")}
            for d in src.findall(".//deviceset")
        }
        physical = {
            n.get("name"): {(p.get("element"), int(p.get("pad"))) for p in n}
            for n in pcb.findall("signals/signal")
        }
        logical = {}
        for net in src.findall(".//nets/net"):
            contacts = set()
            for pin in net.iter("pinref"):
                ref = pin.get("part")
                contacts.add((ref, mapping[parts[ref].get("deviceset")][pin.get("pin")]))
            self.assertGreaterEqual(len(contacts), 2)
            logical[net.get("name")] = contacts
        self.assertEqual(physical, logical)
        self.assertEqual(logical, {n: set(v) for n, v in a.NETS.items()})
        terminals = Counter(t for group in physical.values() for t in group)
        self.assertEqual(
            terminals,
            Counter((r, i + 1) for r, p in a.PARTS.items() for i in range(len(a.MODELS[p[0]]))),
        )
        self.assertEqual(sum(1 for r, i in terminals if r == "U1"), 48)
        for el in pcb.findall("elements/element"):
            r = el.get("name")
            self.assertEqual(el.get("locked") == "yes", r.startswith("J"))
            self.assertEqual(attributes(el), attributes(parts[r]))
            self.assertEqual(attributes(parts[r]), a.PARTS[r][-1])
        board = eagle_model(pcb)
        self.assertEqual((len(board.elements), len(board.pads)), (85, 277))

    def test_currents_and_decoupling(self):
        attrs = {ref: part[-1] for ref, part in a.PARTS.items()}
        core = attrs["U1"]
        pins = core["SUPPLY_CORE"].split(",")
        self.assertEqual(core["SHARE_CORE"], "EQUAL")
        self.assertEqual(Decimal(core["CURRENT_CORE_A"]) / len(pins), Decimal("0.04"))
        total = Decimal(0)
        for i, load in enumerate(["K1", "K2", "J16", "J17"], 1):
            q = "Q" + str(i)
            group = "COIL" if i <= 2 else "LOAD"
            amps = Decimal(attrs[load][f"CURRENT_{group}_A"])
            self.assertEqual(amps, Decimal(attrs[q]["MAX_DRAIN_A"]))
            self.assertEqual(a.PARTS[load][4][:2], ["V12", "OUT" + str(i)])
            self.assertEqual(a.PARTS[q][4], ["GATE" + str(i), "GND", "OUT" + str(i)])
            total += amps
        self.assertEqual(total, Decimal("1.7"))
        pairs = {ref: v["BYPASS_FOR"] for ref, v in attrs.items() if "BYPASS_FOR" in v}
        self.assertEqual(pairs["C24"], "U5.VDD")
        self.assertTrue({"U1." + p for p in pins} <= set(pairs.values()))
        for cap, target in pairs.items():
            ic, pin = target.split(".")
            model, _, _, _, nets, _ = a.PARTS[ic]
            self.assertEqual(a.PARTS[cap][4], [nets[a.MODELS[model].index(pin)], "GND"])

    @unittest.skipUnless(CLI, "KiCad CLI required for native import and rule tests")
    def test_kicad(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            shutil.copytree(
                a.ROOT / "kicad", base / "kicad", ignore=shutil.ignore_patterns("*.kicad_prl", "*.lck")
            )

            def cli(*args):
                subprocess.run([CLI, *args], cwd=base, check=True, timeout=150, stdout=subprocess.PIPE)

            sch = "kicad/atlas48.kicad_sch"
            pcb = "kicad/atlas48.kicad_pcb"
            cli("sch", "erc", "--exit-code-violations", "-o", "erc.txt", sch)
            cli("sch", "export", "netlist", "--format", "kicadxml", "-o", "net.xml", sch)
            xml = ET.parse(base / "net.xml")
            self.assertEqual(
                {
                    n.get("name"): {(x.get("ref"), int(x.get("pin"))) for x in n.findall("node")}
                    for n in xml.findall("nets/net")
                },
                {n: set(v) for n, v in a.NETS.items()},
            )
            for part in xml.findall("components/comp"):
                fields = {f.get("name"): f.text for f in part.findall("fields/field")}
                for key, value in a.PARTS[part.get("ref")][-1].items():
                    self.assertEqual(fields[key], value)
            cli(
                "pcb",
                "import",
                "--format",
                "eagle",
                "-o",
                "from-eagle.kicad_pcb",
                a.ROOT / "eagle/atlas48.brd",
            )
            imported = (base / "from-eagle.kicad_pcb").read_text(encoding="utf-8")
            converted = {}
            for fp in imported.split('(footprint "')[1:]:
                ref = re.search(r'\(property "Reference" "([^"]+)"', fp)[1]
                for pad in fp.split('(pad "')[1:]:
                    if pad.startswith('" np_thru_hole'):
                        continue
                    converted[ref, int(pad.split('"')[0])] = re.search(r'\(net (?:\d+ )?"([^"]+)"', pad)[
                        1
                    ]
            self.assertEqual(converted, {c: n for n, contacts in a.NETS.items() for c in contacts})
            cli("pcb", "drc", "--schematic-parity", "--format", "json", "-o", "drc.json", pcb)
            report = json.loads((base / "drc.json").read_text(encoding="utf-8"))
            self.assertEqual(report["violations"], [])
            self.assertEqual(report["schematic_parity"], [])
            self.assertEqual(len(report["unconnected_items"]), 208)
            # Two probes inside the sensitive region. Only SCL should be rejected.
            text = (base / pcb).read_text(encoding="utf-8").rstrip()[:-1]
            for y, n in [(38, "SCL"), (40, "ADC1")]:
                text += (
                    f'(segment (start 28 {y}) (end 35 {y}) (width 0.2) (layer "F.Cu") '
                    f"(net {list(a.NETS).index(n) + 1}))"
                )
            (base / pcb).write_text(text + ")", encoding="utf-8")
            cli("pcb", "drc", "--format", "json", "-o", "probe.json", pcb)
            probe = json.loads((base / "probe.json").read_text(encoding="utf-8"))
            blocked = [v for v in probe["violations"] if v["type"] == "items_not_allowed"]
            self.assertEqual(len(blocked), 1)
            self.assertIn("SCL", str(blocked[0]))
