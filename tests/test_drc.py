import unittest

from tests.fakes import FakeBridge, err, make_board

import boardapi
import drc


class Attribute(unittest.TestCase):
    def test_nearest_part_by_pad_or_origin(self):
        pts = drc.part_points(make_board())
        out = drc.attribute([err(x=5.4, y=10.1), err(x=10.0, y=3.4)], pts)
        self.assertEqual([e["near"] for e in out], ["R1", "C1"])
        self.assertAlmostEqual(out[0]["near_mm"], 0.141, places=3)

    def test_no_points(self):
        out = drc.attribute([err()], [])
        self.assertIsNone(out[0]["near"])
        self.assertIsNone(out[0]["near_mm"])


class Filters(unittest.TestCase):
    def test_active_excludes_airwires_and_approved(self):
        errs = [err(), err(kind=boardapi.ERR_AIRWIRE), err(state=boardapi.STATE_APPROVED),
                err(kind=boardapi.ERR_WARNING, desc="Wire Stub")]
        self.assertEqual([e["description"] for e in drc.active(errs)], ["Overlap", "Wire Stub"])

    def test_new_errors_is_a_multiset_difference(self):
        a = err(x=1.0, y=1.0)
        b = err(x=2.0, y=2.0)
        self.assertEqual(drc.new_errors([a], [a, b]), [b])
        self.assertEqual(drc.new_errors([a], [a, dict(a)]), [a])        # a second copy is new
        self.assertEqual(drc.new_errors([a, b], [a]), [])
        self.assertEqual(drc.new_errors([], [err(kind=boardapi.ERR_AIRWIRE)]), [])

    def test_new_errors_ignores_sub_micron_jitter(self):
        self.assertEqual(drc.new_errors([err(x=1.0, y=1.0)], [err(x=1.0000004, y=1.0)]), [])

    def test_near_parts(self):
        errs = drc.attribute([err(x=5.5, y=10.0), err(x=14.5, y=10.0), err(x=19.0, y=19.0)],
                             drc.part_points(make_board()))
        self.assertEqual(len(drc.near_parts(errs, ["R1"], 3.0)), 1)
        self.assertEqual(len(drc.near_parts(errs, ["R*"], 3.0)), 2)
        self.assertEqual(len(drc.near_parts(errs, ["R*", "U1"], 0.0)), 2)
        self.assertEqual(drc.near_parts(errs, ["C9"], 3.0), [])

    def test_summarize(self):
        s = drc.summarize([err(), err(), err(kind=1, desc="Wire Stub", layer=304)])
        self.assertEqual(s[("error", "Overlap", 1)], 2)
        self.assertEqual(s[("warning", "Wire Stub", 304)], 1)


class Check(unittest.TestCase):
    def test_runs_drc_without_a_rules_file(self):
        reply = {"doc": {"name": "steinmetz-test"}, "checked": True, "seconds": 0.02,
                 "errors": [err(x=5.5, y=10.0), err(kind=boardapi.ERR_AIRWIRE)]}
        b = FakeBridge([reply])
        res = drc.check(b, make_board(), expect_doc="steinmetz")
        self.assertIn("b.runDrc()", b.scripts[0])         # no argument: rules untouched
        self.assertNotIn(".dru", b.scripts[0])
        self.assertEqual((len(res["active"]), res["airwires"]), (1, 1))
        self.assertEqual(res["active"][0]["near"], "R1")

    def test_no_run_reads_the_live_list(self):
        b = FakeBridge([{"doc": {}, "checked": False, "seconds": 0.0, "errors": []}])
        boardapi.run_drc(b, run=False)
        self.assertIn("if False:", b.scripts[0])


if __name__ == "__main__":
    unittest.main()
