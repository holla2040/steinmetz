"""Keep the off-board trial distinct from the seed-23 routed benchmark."""

import csv
import re
import unittest

from scripts import atlas48


class Board11(unittest.TestCase):
    def test_seed_2040(self):
        root = atlas48.ROOT / "board11-2040"
        with (root / "placement.csv").open(encoding="utf8", newline="") as stream:
            expected = {row["reference"]: row for row in csv.DictReader(stream)}
        self.assertEqual(set(expected), set(atlas48.PARTS))
        self.assertEqual(len(expected), 85)
        pcb = (root / "kicad/atlas48.kicad_pcb").read_text(encoding="utf8")
        seen = set()
        for block in pcb.split('\n\t(footprint "Atlas48:')[1:]:
            name = block.split('"', 1)[0]
            ref = re.search(r'\(property "Reference" "([^"]+)"', block)[1]
            self.assertNotIn(ref, seen)
            seen.add(ref)
            row = expected[ref]
            self.assertEqual(row["package"], name)
            self.assertEqual(name, atlas48.PARTS[ref][0])
            pose = re.search(r"\(at ([^()]+)\)", block)[1].split()
            x, y = map(float, pose[:2])
            angle = float(pose[2]) if len(pose) == 3 else 0
            self.assertEqual(x, float(row["x_mm"]))
            self.assertEqual(y, float(row["kicad_y_mm"]))
            self.assertAlmostEqual(108 - y, float(row["fusion_y_mm"]))
            self.assertEqual(angle % 360, int(row["ccw_deg"]))
            locked = ref.startswith("J")
            self.assertEqual(locked, row["locked"] == "1")
            self.assertEqual(locked, "(locked yes)" in block.split("(at ", 1)[0])
            if locked:
                self.assertEqual((x, y), atlas48.PARTS[ref][2])
            model = f"Atlas48.3dshapes/{name}.wrl"
            self.assertIn('(model "${KIPRJMOD}/' + model + '"', block)
            self.assertTrue((root / "kicad" / model).is_file())
        self.assertEqual(seen, set(expected))
        self.assertNotIn("\n\t(segment", pcb)
        self.assertNotIn("\n\t(via\n", pcb)
