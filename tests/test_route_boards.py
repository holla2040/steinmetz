import math
import unittest
import xml.etree.ElementTree as ET

from scripts.route_boards import check_import, paired, router_stats, wire_length


class RoutingTrials(unittest.TestCase):
    def test_actual_grid_and_passes_come_from_final_report(self):
        report = """Signals : 11   RoutingGrid: 12.5 mil  Layers: 2
Passname          : Busses    Route Optimize1
Final             : 100.0% finished"""
        self.assertEqual(router_stats(report), dict(grid="12.5 mil", layers=2,
                         reported_pct=100., passes="Busses Route Optimize1"))
        with self.assertRaises(ValueError):
            router_stats(report.split("Final")[0])

    def test_only_shared_complete_multi_contact_nets(self):
        def run(opens):
            signals = {n: {"contacts": count, "vias": 1}
                       for n, count in zip("ABCD", (2, 3, 2, 1))}
            return {"live": {"signals": signals, "airwires": [{"signal": n} for n in opens]},
                    "geometry": {"wire_mm": dict(A=10, B=20, C=30, D=40)}}
        a, b = run("AA"), run("B")
        b["geometry"]["wire_mm"]["C"] = 25
        self.assertEqual(list(paired(a, b)), [dict(shared_nets=1, shared_mm=x, shared_vias=1)
                                              for x in (30, 25)])
        b["live"]["signals"]["C"]["contacts"] = 4
        with self.assertRaises(ValueError):
            list(paired(a, b))

    def test_signed_arcs(self):
        wire = ET.fromstring('<wire x1="0" y1="0" x2="3" y2="4"/>')
        self.assertEqual(wire_length(wire), 5.)
        for curve in ("180", "-180"):
            wire.set("curve", curve)
            self.assertAlmostEqual(wire_length(wire), math.pi * 2.5)

    def test_preexisting_copper_or_changed_pose_stops_trial(self):
        board = ET.fromstring('<board><elements><element name="J" x="1" y="2" locked="yes" '
                              'rot="MR90"/></elements><signals><signal name="A">'
                              '<contactref/></signal></signals></board>')
        live = dict(elements={"J": dict(x=1, y=2, angle=90, locked=True, mirror=True)},
                    signals={"A": dict(contacts=1, wires=0, vias=0)})
        check_import(board, live)
        live["signals"]["A"]["vias"] = 1
        with self.assertRaises(ValueError):
            check_import(board, live)
        live["signals"]["A"]["vias"] = 0
        live["elements"]["J"]["mirror"] = False
        with self.assertRaises(ValueError):
            check_import(board, live)
