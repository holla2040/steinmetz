import unittest

from tests.fakes import FakeBridge

import schematic


class SchematicScripts(unittest.TestCase):
    def test_add_parts_script(self):
        b = FakeBridge([{"doc": {}, "added": ["R1"], "failed": [], "parts": {"R1": "10k"}}])
        parts = [{"name": "R1", "ref": "ref-1", "x": 25.4, "y": 50.8, "value": "10k",
                  "angle": 90}]
        res = schematic.add_parts(b, parts, expect_doc="Untitled")
        self.assertEqual(res["added"], ["R1"])
        s = b.scripts[0]
        self.assertIn(repr(parts), s)
        self.assertIn("_pt(p['x'], p['y'])", s)           # mm -> internal units in Fusion
        self.assertIn("adsk.doEvents()", s)               # bulk writes slow down without it
        self.assertIn("_expect('Untitled')", s)

    def test_connect_default_policy_fails_on_conflict(self):
        reply = {"doc": {}, "nets": [], "failed": [], "mismatch": [], "open_pins": []}
        b = FakeBridge([reply, reply])
        nets = [{"name": "GND", "class": "PWR", "pins": ["U1.GND", "C1.2"]}]
        schematic.connect(b, nets)
        self.assertIn("FailOnConflictNetMergePolicy", b.scripts[0])
        schematic.connect(b, nets, merge=True)
        self.assertIn("NetMergePolicies.MergeNetMergePolicy", b.scripts[1])
        self.assertIn("sheet.nets.addByPins", b.scripts[1])   # sheet nets, not Schematic.nets

    def test_other_scripts_compile(self):
        b = FakeBridge([["r"], {}, [], {}])
        self.assertEqual(schematic.find_refs(b, [("holla", "R", "-0603")]),
                         {("holla", "R", "-0603"): "r"})
        schematic.add_net_class(b, "PWR", 0.5, 0.4, 0.2)
        schematic.open_pins(b)
        schematic.erc(b)
        self.assertIn("'ERC;'", b.scripts[3])

if __name__ == "__main__":
    unittest.main()
