import unittest

from tests.fakes import make_board

from place import Placer, is_power, mst_len


class IsPower(unittest.TestCase):
    def test_no_pour_information_uses_names_and_pin_count(self):
        for poured in (None, set()):
            self.assertTrue(is_power("GND", 3, [], poured))
            self.assertTrue(is_power("3V3", 2, [], poured))
            self.assertTrue(is_power("BUS_EN", 8, [], poured))
            self.assertFalse(is_power("BUS_EN", 7, [], poured))

    def test_with_pours_fan_out_alone_is_not_a_plane(self):
        poured = {"GND", "SHIELD"}
        self.assertTrue(is_power("SHIELD", 2, [], poured))       # poured, odd name
        self.assertTrue(is_power("GND", 30, [], poured))
        self.assertTrue(is_power("3V3", 5, [], poured))          # supply name, pour not drawn yet
        self.assertFalse(is_power("BUS_EN", 12, [], poured))     # high fan-out signal

    def test_user_patterns_always_win(self):
        self.assertTrue(is_power("BUS_EN", 2, ["BUS_*"], {"GND"}))
        self.assertTrue(is_power("BUS_EN", 2, ["BUS_*"], None))


class PlacerInputs(unittest.TestCase):
    def names(self, placer, ids):
        return sorted(placer.b.signals[i] for i in ids)

    def test_default_ignore_set(self):
        p = Placer(make_board(), [], 0.1, 1.0, grid_mode="none", only=["R*"])
        self.assertEqual(self.names(p, p.ignore), ["GND"])
        self.assertEqual(sorted(p.b.elements[e].name for e in p.movable), ["R1", "R2"])

    def test_poured_and_hidden_nets_are_ignored(self):
        p = Placer(make_board(), [], 0.1, 1.0, grid_mode="none", only=["R*"],
                   poured={"EN"}, hidden={"B"})
        self.assertEqual(self.names(p, p.ignore), ["B", "EN", "GND"])

    def test_locked_parts_are_frozen_and_reported(self):
        p = Placer(make_board(), [], 0.1, 1.0, grid_mode="none", only=["R*", "C1"],
                   locked={"R2", "U1"})
        self.assertEqual(sorted(p.b.elements[e].name for e in p.movable), ["C1", "R1"])
        self.assertEqual(p.locked_skipped, ["R2"])          # U1 was never selected
        self.assertIn(3, p.anchors)

    def test_model_airwire_matches_hand_sum(self):
        p = Placer(make_board(), [], 0.1, 1.0, grid_mode="none", only=["R*"])
        want = 3.5 + 3.5 + mst_len([(15.5, 10.0), (10.0, 3.5)])   # A + B + EN
        self.assertAlmostEqual(p.airwire(p.orig), want, places=9)


class FusionReport(unittest.TestCase):
    """The lines place.py prints from Fusion's own data after the verify step."""

    def run_report(self, replies, moved=("R1",), no_drc=False, drc_before=None):
        import contextlib
        import io
        import types

        import place
        from tests.fakes import FakeBridge, make_live
        args = types.SimpleNamespace(doc="steinmetz", no_drc=no_drc)
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            place._report_fusion(FakeBridge(replies), args, make_live(), {"GND"}, 12.596,
                                 make_board(), list(moved), drc_before)
        return buf.getvalue()

    def test_airwire_lines_and_clean_drc(self):
        from tests.fakes import make_live
        after = make_live()
        out = self.run_report([{"doc": {}, "checked": True, "seconds": 0.03,
                                "errors": []}, after])
        self.assertIn("Fusion airwires, signal nets: 15.5 mm  ->  15.5 mm", out)
        self.assertIn("(5 -> 5 airwires)", out)
        self.assertIn("0 -> 0 active error(s); 0 new, 0 of them within 3 mm", out)
        self.assertIn("Fusion and the model differ", out)        # 15.5 vs the 12.596 passed in

    def test_new_errors_are_listed_and_nothing_is_rolled_back(self):
        from tests.fakes import err, make_live
        before = {"errors": [err(x=19.0, y=19.0)], "active": [err(x=19.0, y=19.0)]}
        after_errs = [err(x=19.0, y=19.0), err(x=5.4, y=10.0, desc="Clearance")]
        out = self.run_report([{"doc": {}, "checked": True, "seconds": 0.03,
                                "errors": after_errs}, make_live()], drc_before=before)
        self.assertIn("1 -> 2 active error(s); 1 new, 1 of them within 3 mm", out)
        self.assertIn("Clearance", out)
        self.assertIn("near R1", out)
        self.assertIn("nothing was rolled back", out)

    def test_drc_failure_does_not_hide_airwire_measurements(self):
        from bridge import FusionError
        from tests.fakes import make_live
        out = self.run_report([FusionError("check failed"), make_live()])
        self.assertIn("DRC after the write failed", out)
        self.assertIn("Fusion airwires, signal nets", out)

    def test_airwire_read_failure_does_not_hide_drc(self):
        from bridge import FusionError
        out = self.run_report([{"doc": {}, "checked": True, "seconds": 0.03,
                                "errors": []}, FusionError("no Board.airWires")])
        self.assertIn("Could not re-read", out)
        self.assertIn("0 -> 0 active error(s)", out)

    def test_no_drc_skips_the_check(self):
        from tests.fakes import make_live
        out = self.run_report([make_live()], no_drc=True)
        self.assertNotIn("DRC", out)

    def test_read_live_falls_back_but_never_hides_a_wrong_document(self):
        import contextlib
        import io

        import place
        from bridge import FusionError
        from tests.fakes import FakeBridge
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertIsNone(place._read_live(FakeBridge([FusionError("no Board.airWires")]),
                                               None))
        with self.assertRaises(FusionError):
            place._read_live(FakeBridge([FusionError(
                "active document is 'comet brd', expected a name containing 'steinmetz'; "
                "nothing was changed")]), "steinmetz")


if __name__ == "__main__":
    unittest.main()
