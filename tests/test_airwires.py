import unittest

from tests.fakes import make_board, make_live

import airwires


class AirwireCompare(unittest.TestCase):
    def test_unrouted_board_agrees(self):
        res = airwires.compare(make_board(), make_live())
        self.assertEqual(res["mismatched"], [])
        self.assertAlmostEqual(res["mst_total"], res["fusion_total"], places=3)

    def test_wrong_pad_position_is_a_mismatch(self):
        live = make_live()
        live["airwires"][0]["length"] += 0.5
        res = airwires.compare(make_board(), live)
        self.assertEqual(res["mismatched"], ["A"])
        self.assertEqual(res["nets"][0]["net"], "A")        # worst first

    def test_routed_or_poured_nets_are_left_out_of_the_verdict(self):
        live = make_live()
        live["airwires"] = [a for a in live["airwires"] if a["signal"] != "GND"]
        live["signals"]["GND"]["pour_layers"] = [304]
        live["airwires"] = [a for a in live["airwires"] if a["signal"] != "A"]
        live["signals"]["A"]["wires"] = 1
        res = airwires.compare(make_board(), live)
        status = {r["net"]: r["status"] for r in res["nets"]}
        self.assertEqual(status, {"A": "routed", "GND": "routed", "B": "ok", "EN": "ok"})
        self.assertEqual(res["mismatched"], [])
        self.assertLess(res["fusion_total"], res["mst_total"])
        self.assertAlmostEqual(res["unrouted_mst"], res["unrouted_fusion"], places=3)

if __name__ == "__main__":
    unittest.main()
