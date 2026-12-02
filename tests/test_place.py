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


if __name__ == "__main__":
    unittest.main()
