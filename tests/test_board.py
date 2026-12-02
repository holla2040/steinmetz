import unittest

from tests.fakes import FakeBridge, make_board, make_live

import board
import boardapi
import bridge


class PadBoxes(unittest.TestCase):
    def test_smd_rectangle_and_rotation(self):
        g = {"smds": [{"name": "1", "x": -0.8, "y": 0.0, "dx": 0.9, "dy": 0.6, "angle": 0},
                      {"name": "2", "x": 0.8, "y": 0.0, "dx": 0.9, "dy": 0.6, "angle": 90}],
             "pads": []}
        a, b = board.pad_boxes(g)
        for got, want in zip((a.x1, a.y1, a.x2, a.y2), (-1.25, -0.3, -0.35, 0.3)):
            self.assertAlmostEqual(got, want)
        self.assertAlmostEqual(b.x2 - b.x1, 0.6)          # turned 90 degrees
        self.assertAlmostEqual(b.y2 - b.y1, 0.9)

    def test_through_hole_pad_and_automatic_diameter(self):
        g = {"smds": [], "pads": [{"name": "1", "x": 0, "y": 0, "diameter": 1.9, "drill": 1.0},
                                  {"name": "2", "x": 2.54, "y": 0, "diameter": 0, "drill": 1.0}]}
        a, b = board.pad_boxes(g)
        self.assertAlmostEqual(a.x2 - a.x1, 1.9)
        self.assertAlmostEqual(b.x2 - b.x1, 1.0 + 2 * board.AUTO_PAD_RING)

    def test_apply_replaces_only_known_elements(self):
        brd = make_board()
        old_u1 = brd.contact_boxes[1]
        n = board.apply_pad_geometry(brd, {
            "R1": {"smds": [{"name": "1", "x": 0, "y": 0, "dx": 1, "dy": 1, "angle": 0}],
                   "pads": []},
            "X9": {"smds": [], "pads": []}})
        self.assertEqual(n, 1)
        self.assertEqual(brd.pad_source, "api")
        self.assertEqual(len(brd.contact_boxes[2]), 1)
        self.assertEqual(brd.contact_boxes[2][0].x2, 0.5)
        self.assertIs(brd.contact_boxes[1], old_u1)

    def test_read_board_falls_back_when_the_api_read_fails(self):
        rows = {"electronics.Element": [{"object_id": 1, "name": "R1", "value": "1k", "x": 1.0,
                                         "y": 2.0, "angle": 0, "package_object_id": 7,
                                         "mirror": False}],
                "electronics.Package": [{"object_id": 7, "name": "0603", "x1": -1, "y1": -1,
                                         "x2": 1, "y2": 1}]}
        b = FakeBridge([bridge.FusionError("no object API")], rows)
        brd = board.read_board(b)
        self.assertEqual(brd.pad_source, "mcp")
        self.assertEqual(brd.by_name()["R1"].x, 1.0)
        b = FakeBridge([{"R1": {"package": "0603", "pads": [],
                                "smds": [{"name": "1", "x": 0, "y": 0, "dx": 0.8, "dy": 0.9,
                                          "angle": 0, "layer": 1}]}}], rows)
        brd = board.read_board(b)
        self.assertEqual(brd.pad_source, "api")
        self.assertAlmostEqual(brd.contact_boxes[1][0].y2, 0.45)


class LiveHelpers(unittest.TestCase):
    def test_poured_hidden_totals_connections(self):
        live = make_live()
        live["signals"]["GND"]["pour_layers"] = [304]
        live["signals"]["B"]["airwires_hidden"] = True
        self.assertEqual(boardapi.poured_nets(live), {"GND"})
        self.assertEqual(boardapi.hidden_nets(live), {"B"})
        self.assertAlmostEqual(boardapi.airwire_total(live, {"GND", "EN"}), 7.0)
        self.assertEqual(boardapi.connection_counts(live), (5, 5))

    def test_scripts_compile_and_use_only_valid_wires(self):
        b = FakeBridge([{}, {}])
        boardapi.read_live(b, expect_doc="steinmetz")
        boardapi.read_pad_geometry(b)
        self.assertIn("_valid_wires(s)", b.scripts[0])
        self.assertNotIn("get3dPcbDesign", "".join(b.scripts))

if __name__ == "__main__":
    unittest.main()
