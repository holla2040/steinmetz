import unittest

from tests.fakes import FakeBridge, make_board, make_live

import board
import boardapi
import bridge


class DocumentUnits(unittest.TestCase):
    def test_imported_inch_board_has_mm_geometry_and_only_board_outline(self):
        rows = {
            "electronics.Element": [dict(object_id=1, name="R1", x=1, y=.5,
                                         angle=90, package_object_id=7)],
            "electronics.Package": [dict(object_id=7, name="0603", x1=-.1, y1=-.1,
                                         x2=.1, y2=.1)],
            "electronics.ContactRef": [dict(element_object_id=1, contact_object_id=3,
                                             signal_object_id=4)],
            "electronics.Smd": [dict(contact_object_id=3, x=1, y=.45, dx=.02, dy=.01)],
            "electronics.Wire": [
                dict(layer=20, x1=0, y1=0, x2=2, y2=.9, package_object_id=0),
                dict(layer=20, x1=-1, y1=-1, x2=3, y2=3, package_object_id=7),
                dict(layer=39, x1=-.05, y1=0, x2=.05, y2=0, width=.02, package_object_id=7)],
        }
        b = FakeBridge()
        b.electronics_read = bridge.FusionBridge.electronics_read.__get__(b)
        b._tool = lambda _, args: dict(coordinate_unit="inch",
                                       items=rows.get(args["entity_type"], []))
        brd = board.read_board(b, api_geometry=False)
        for actual, expected in zip(brd.outline, (0, 0, 50.8, 22.86)):
            self.assertAlmostEqual(actual, expected)
        self.assertEqual(brd.elements[1].angle, 90)
        self.assertAlmostEqual(brd.elements[1].x, 25.4)
        self.assertAlmostEqual(brd.packages[7]["x1"], -2.54)
        self.assertAlmostEqual(brd.pads[0].y, 11.43)
        self.assertAlmostEqual(brd.exclude_boxes[1][0].x2, 1.524)

    def test_raw_reads_preserved_and_each_page_converted_once(self):
        from unittest.mock import Mock
        b = bridge.FusionBridge()
        b._tool = Mock(side_effect=[
            dict(items=[{"x": 1}], coordinate_unit="inch"),
            dict(items=[{"x": 100}], coordinate_unit="mil", pagination={"hasMore": True}),
            dict(items=[{"x": 2.54}], coordinate_unit="mm"),
            dict(items=[{"x": 3}]),
            dict(items=[{"x": 1}], coordinate_unit="unknown"),
        ])
        self.assertEqual(b.electronics_read("electronics.Pad")[0]["x"], 1)
        rows = b.electronics_read("electronics.Pad", mm_fields=("x",))
        self.assertEqual([r["x"] for r in rows], [2.54, 2.54])
        self.assertEqual(b.electronics_read("electronics.Pad", mm_fields=("x",))[0]["x"], 3)
        with self.assertRaises(bridge.FusionError):
            b.electronics_read("electronics.Pad", mm_fields=("x",))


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

    def test_offset_usb_mount_extends_along_local_axis_before_rotation(self):
        # Feather X3, SPRT@1. A diameter-only box allowed R7 to touch the pad.
        g = {"X3": {"pads": [dict(x=-3.3, y=.9, shape="offset", angle=180,
                                   diameter=1.2, drill=.8)]}}
        b = FakeBridge([g, {"psElongationOffset": "100"}])
        a, = board.pad_boxes(boardapi.read_pad_geometry(b)["X3"])
        for got, want in zip((a.x1, a.y1, a.x2, a.y2), (-5.1, .3, -2.7, 1.5)):
            self.assertAlmostEqual(got, want)

    def test_long_pad_uses_board_percentage_symmetrically(self):
        g = {"J1": {"pads": [dict(x=0, y=0, shape="long", angle=90,
                                   diameter=2, drill=.8)]}}
        b = FakeBridge([g, {"psElongationLong": "50"}])
        a, = board.pad_boxes(boardapi.read_pad_geometry(b)["J1"])
        for got, want in zip((a.x1, a.y1, a.x2, a.y2), (-1, -1.5, 1, 1.5)):
            self.assertAlmostEqual(got, want)

    def test_board_clearance_still_combines_net_and_rule(self):
        b = FakeBridge([{"net_class": .18, "mdPadPad": "8mil"}])
        self.assertAlmostEqual(boardapi.read_clearance(b)["clearance"], .2032)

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
