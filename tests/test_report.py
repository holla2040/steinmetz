import unittest

from tests.fakes import make_board, make_live

import report


class Report(unittest.TestCase):
    def test_unrouted_numbers(self):
        snap = report.build(make_board(), make_live(), None, "before")
        self.assertEqual(snap["plane_nets"], ["GND"])
        self.assertEqual((snap["connections"], snap["connections_routed"]), (5, 0))
        self.assertEqual(snap["signal_connections"], 3)
        self.assertEqual(snap["completion_pct"], 0.0)
        self.assertAlmostEqual(snap["signal_airwire_mm"], snap["model_mst_mm"], places=3)
        self.assertNotIn("drc_errors", snap)

    def test_routed_and_drc_numbers(self):
        live = make_live()
        live["airwires"] = [a for a in live["airwires"] if a["signal"] not in ("A", "B")]
        live["signals"]["A"].update(wires=1, routed_length=3.5)
        live["signals"]["B"].update(wires=2, vias=1, routed_length=5.0)
        check = {"seconds": 0.03, "active": [
            {"type": 2, "state": 0, "code": 19, "description": "Overlap", "layer": 1,
             "x": 1, "y": 1, "near": "R1", "near_mm": 0.2}]}
        snap = report.build(make_board(), live, check, "routed")
        self.assertEqual((snap["connections_routed"], snap["signal_connections_routed"]), (2, 2))
        self.assertEqual(snap["signal_completion_pct"], 66.7)
        self.assertEqual((snap["wires"], snap["vias"], snap["routed_mm"]), (3, 1, 8.5))
        self.assertEqual(snap["drc_errors"], 1)
        self.assertEqual(snap["drc_by_part"], {"R1": 1})

    def test_table_lines_up_snapshots(self):
        a = report.build(make_board(), make_live(), None, "before")
        b = dict(a, label="after", airwires=2)
        lines = report.table([a, b])
        self.assertIn("before", lines[0])
        self.assertIn("after", lines[0])
        row = next(l for l in lines if l.startswith("Airwires (all nets)"))
        self.assertEqual(row.split()[-2:], ["5", "2"])


if __name__ == "__main__":
    unittest.main()
