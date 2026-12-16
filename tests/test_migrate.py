import copy
import unittest

import tests.fakes  # noqa: F401  (puts src/ on the path)

import migrate

MAP = {"library": "L",
       "footprints": [{"old": "SMA", "new": "D-SMA", "addAngle": 180, "status": "done", "libraryVersion": 7},
                      {"old": "SMC", "new": "D-SMC", "addAngle": 180, "status": "planned"}],
       "devices": [{"old": "DIODE", "new": "D", "status": "done", "libraryVersion": 9, "versions": {"-A": "-SMA"}},
                   {"old": "ZENER", "new": "D-ZENER", "status": "done", "libraryVersion": 9, "addSymbolAngle": 90,
                    "versions": {}},
                   {"old": "LED", "new": "LED", "status": "done", "libraryVersion": 9,
                    "versions": {"-0603": "-0603-CHIP"}}]}


def part(deviceset, device, package, library="L", symbols=1):
    pins = {"A": [0, 0, "GND"], "C": [5, 0, "VCC"]}
    return {"library": library, "deviceset": deviceset, "device": device, "package": package, "value": "",
            "instances": [{"sheet": 1, "x": 0, "y": 0, "angle": 0, "mirror": False, "texts": {}, "pins": pins,
                           "attributes": {"LCSC": "C1"}} for _ in range(symbols)]}


def state(**parts):
    return {"parts": parts, "wires": 3, "vias": 1, "airwires": 0,
            "elements": {n: {"x": 10, "y": 10, "angle": 0, "mirror": False, "package": p["package"], "texts": {},
                             "pads": {"A": [12, 10, "GND"], "C": [8, 10, "VCC"]}}
                         for n, p in parts.items() if p["package"]}}


class Plan(unittest.TestCase):
    def test_renamed_deleted_unchanged_and_foreign_parts(self):
        p = migrate.plan(state(D1=part("DIODE", "-A", "SMA"), D2=part("ZENER", "-B", "SMB"), R1=part("R", "-0603", "R"),
                               U1=part("DIODE", "-A", "SMA", library="OTHER"), G1=part("GND", "", None)), MAP)
        self.assertEqual([(r["part"], r["new"], r["angle"], r["symbol_angle"]) for r in p["replace"]],
                         [("D1", ["D", "-SMA"], 180, 0), ("D2", ["D-ZENER", "-B"], None, 90)])
        self.assertEqual((p["update"], p["blocked"]), (["R1"], []))

    def test_same_device_name_with_a_new_version_name(self):
        p = migrate.plan(state(D1=part("LED", "-0603", "X"), D2=part("LED", "-0603-CHIP", "Y")), MAP)
        self.assertEqual([r["part"] for r in p["replace"]], ["D1"])
        self.assertEqual(p["update"], ["D2"])

    def test_planned_footprint_and_several_symbols_are_blocked(self):
        p = migrate.plan(state(D1=part("DIODE", "-C", "SMC"), D2=part("DIODE", "-A", "SMA", symbols=2)), MAP)
        self.assertEqual([n for n, _ in p["blocked"]], ["D1", "D2"])
        self.assertEqual(p["replace"], [])

    def test_the_real_map_is_complete(self):
        m = migrate.load_map()
        for kind in ("footprints", "devices"):
            for row in m[kind]:
                if row["status"] == "done":
                    self.assertIsInstance(row["libraryVersion"], int, row["old"])


class Turns(unittest.TestCase):
    def test_swapped_pads_need_half_a_turn(self):
        was, now = {"A": (12, 10), "C": (8, 10)}, {"A": (7.9, 10), "C": (12.1, 10)}
        deg, off = migrate.best_turn(was, now, (10, 10))
        self.assertEqual(deg, 180)
        self.assertAlmostEqual(off, 0.1)

    def test_a_flat_symbol_turns_up_by_90(self):
        self.assertEqual(migrate.best_turn({"A": (0, -2), "C": (0, 2)}, {"A": (-2, 0), "C": (2, 0)}, (0, 0))[0], 90)

    def test_no_common_names_stops(self):
        with self.assertRaises(migrate.Stop):
            migrate.best_turn({"1": (0, 0)}, {"A": (0, 0)}, (0, 0))

    def test_mirrored_parts_count_backwards(self):
        self.assertEqual(migrate.turned(30, False, 90), 120)
        self.assertEqual(migrate.turned(30, True, 90), 300)
        self.assertEqual(migrate.orientation(300, True), "MR300")


class Compare(unittest.TestCase):
    def setUp(self):
        self.before = state(D1=part("DIODE", "-A", "SMA"), R1=part("R", "-0603", "R"))
        self.after = copy.deepcopy(self.before)
        self.after["parts"]["D1"].update(deviceset="D", device="-SMA")
        self.after["elements"]["D1"].update(angle=180)
        self.new = {"D1": ["D", "-SMA"]}

    def bad(self):
        return "; ".join(migrate.compare(self.before, self.after, self.new))

    def test_as_planned(self):
        self.assertEqual(self.bad(), "")

    def test_swapped_pads_are_caught_although_airwires_read_zero(self):
        self.after["elements"]["D1"]["pads"] = {"A": [8, 10, "GND"], "C": [12, 10, "VCC"]}
        self.assertEqual(self.after["airwires"], 0)
        self.assertIn("D1 pad A moved 4.00 mm", self.bad())

    def test_other_damage_is_caught(self):
        cases = [(lambda a: a["elements"]["D1"]["pads"]["A"].__setitem__(2, "VCC"), "pad A is on net VCC"),
                 (lambda a: a["elements"]["R1"].update(angle=90), "R1 turned"),
                 (lambda a: a["elements"]["R1"].update(x=11), "R1 moved"),
                 (lambda a: a["parts"]["R1"].update(value="10k"), "R1 has value"),
                 (lambda a: a["parts"]["D1"]["instances"][0].update(attributes={}), "attribute LCSC"),
                 (lambda a: a["parts"]["D1"]["instances"][0].update(pins={"A": [0, 1, "GND"], "C": [5, 0, "VCC"]}),
                  "pin A moved away"),
                 (lambda a: a["parts"].pop("R1"), "R1 is gone"), (lambda a: a.update(airwires=1), "1 airwires"),
                 (lambda a: a.update(wires=2), "2 wires")]
        good = self.after
        for damage, text in cases:
            self.after = copy.deepcopy(good)
            damage(self.after)
            self.assertIn(text, self.bad())


if __name__ == "__main__":
    unittest.main()
