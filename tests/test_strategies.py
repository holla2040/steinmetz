import contextlib
import io
import unittest
from unittest.mock import patch

import numpy as np

from tests.fakes import make_board, make_live
import place
import strategies as st
from scripts.compare_placement import fanout, path


def example():
    b, refs, specs = fanout(4)
    p = place.Placer(b, [], .1, 1, only=refs, grid_step=.05)
    return p, st.pair_targets(p, specs)


class Objectives(unittest.TestCase):
    def test_pair_targets_must_be_explicit_and_unambiguous(self):
        p, _ = example()
        for bad in (["C1"], ["U1=C1"], ["C1=R1"], ["C1=U9"], ["C1=J1"],
                    ["C1=U1", "C1=U1"]):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                st.pair_targets(p, bad)

    def test_pair_uses_both_ignored_nets_and_jumps_to_fixed_pins(self):
        p, targets = example()
        e, = targets
        self.assertEqual(p._incident_nets(e), [])
        self.assertEqual(len(targets[e].pads), 2)
        initial = p.improve(*p.place())
        result = st.refine(p, *initial, "affinity", targets)
        self.assertLess(st.metrics(p, *result, targets).pair_mm, 3)
        self.assertGreater(st.metrics(p, *initial, targets).pair_mm, 10)
        self.assertAlmostEqual(p.airwire(*initial), p.airwire(*result))
        self.assertEqual(result[0][1], p.orig[1])

    def test_buried_pins_can_pull_a_part_to_the_package_edge(self):
        b, _, specs = fanout(4)
        for pad in b.pads_of(1):
            if pad.signal_id in (101, 102):
                pad.x = b.elements[1].x
        p = place.Placer(b, [], .1, 1, only=["C1"], grid_step=.05)
        targets = st.pair_targets(p, specs)
        layout = st.refine(p, p.orig, {}, "affinity", targets)
        self.assertLess(st.metrics(p, *layout, targets).pair_mm, 9)

    def test_pressure_is_sensitive_to_collinear_shared_corridors(self):
        a = ((0, 0), (4, 0))
        b = ((0, 3), (4, 3))
        loads = st._demand([a], (0, 0))
        self.assertAlmostEqual(sum(loads.values()), 2)
        self.assertGreater(st._pressure(loads, loads),
                           st._pressure(st._demand([b], (0, 0)), loads))
        self.assertAlmostEqual(st._pressure(loads, loads) + st._pressure(loads, {}),
                               st._pressure(st._demand([a, a], (0, 0)), {}))

    def test_two_paths_endpoint_exemption_and_clearance(self):
        edge = np.array([[[[0., 0.], [4., 2.]]]])
        pads = np.array([[[-.2, -.2, .2, .2], [.9, .9, 1.1, 1.1],
                          [1., .1, 1.2, .2]]])
        self.assertEqual(st._blocked(edge, pads, 0).tolist(), [[[True, False]]])
        self.assertTrue(st._blocked(edge, pads, .11).all())
        self.assertFalse(st._blocked(edge, pads[:, :1], .11).any())

    def test_moving_pad_can_block_a_fixed_connection(self):
        p, targets = example()
        e, = targets
        edge = np.array([[[11., 3.], [15., 3.]]])
        esc = st._Escape(p, e, p.orig, {}, edge)
        costs = esc.score(np.array([[12., 3.], [12., 5.]]), 0, np.empty((2, 0, 2, 2)))
        self.assertEqual(costs.tolist(), [1, 0])

    def test_grid_router_can_detour_but_cannot_pass_a_solid_barrier(self):
        wall = {(3, y): 2 for y in range(1, 6)}
        self.assertIsNone(path((1, 3), (5, 3), (6, 6), wall, 1))
        wall.pop((3, 5))
        self.assertIn((3, 5), path((1, 3), (5, 3), (6, 6), wall, 1))


class Placement(unittest.TestCase):
    def test_routing_modes_improve_their_global_scores(self):
        p, _ = example()
        seed = p.improve(*p.place())
        for mode in ("escape", "congestion"):
            def cost(layout):
                m = st.metrics(p, *layout, {})
                penalty = m.pressure if mode == "congestion" else st.BLOCKED_WEIGHT*m.blocked
                return p._global_cost(*layout) + penalty

            result = st.refine(p, *seed, mode, {})
            self.assertLess(cost(result), cost(seed) - 1e-8)
            self.assertEqual(result, st.refine(p, *seed, mode, {}))
            st.validate(p, *result)

    def test_mirrors_locks_and_displacement(self):
        b, refs, specs = fanout(4)
        b.by_name()["C1"].mirror = True
        p = place.Placer(b, [], .1, 1, only=refs, locked={"R1"}, grid_step=.05)
        targets = st.pair_targets(p, specs)
        e, = targets
        for mode in st.STRATEGIES[1:]:
            c, r = st.refine(p, p.orig, {}, mode, targets, max_disp=1)
            st.validate(p, c, r, 1)
            self.assertEqual(r.get(e, 0), 0)
            self.assertEqual(c[4], p.orig[4])
            self.assertEqual(p.orig[e], (12, 3))

    def test_reject_illegal_seed_or_no_geometry(self):
        p, targets = example()
        e, = targets
        for bad in (p.orig[1], (0, 0), (12.001, 3)):
            with self.assertRaises(ValueError):
                st.refine(p, {**p.orig, e: bad}, {}, "affinity", targets)
        p.b.contact_boxes.clear()
        with self.assertRaisesRegex(ValueError, "pad geometry"):
            st.refine(p, p.orig, {}, "escape", {})

    def test_dry_run_never_enters_write_path_or_calls_drc(self):
        args = ["place", "--nogrid", "--only", "R1", "--clearance", ".1",
                "--strategy", "escape", "--dry-run"]
        with patch("sys.argv", args), patch("place.FusionBridge") as bridge, \
                patch("place._read_live", return_value=make_live()), \
                patch("place.read_board", return_value=make_board()), \
                patch("place.drc_mod.check") as drc, \
                contextlib.redirect_stdout(io.StringIO()) as out:
            place.main()
        drc.assert_not_called()
        instance = bridge.return_value.connect.return_value
        instance.violation_mode.assert_not_called()
        instance.run_eagle_batch.assert_not_called()
        self.assertIn("Dry run", out.getvalue())
        self.assertIn("blocked escapes", out.getvalue())


if __name__ == "__main__":
    unittest.main()
