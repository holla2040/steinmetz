import json
import sys
import unittest

from tests import fake_fusion
from tests.fakes import FakeBridge, make_live

import boardapi
import bridge
import route


class PlanStubs(unittest.TestCase):
    def test_shortest_first_and_length_limit(self):
        plan = route.plan_stubs(make_live(), max_length=5.0)
        self.assertEqual([(c["signal"], c["start"]) for c in plan],
                         [("A", "U1.1"), ("B", "U1.2"), ("GND", "U1.3")])
        self.assertTrue(all(c["length"] <= 5.0 for c in plan))
        self.assertEqual(len(route.plan_stubs(make_live(), max_length=50.0)), 5)

    def test_skip_nets_only_parts_and_net_globs(self):
        live = make_live()
        self.assertEqual({c["signal"] for c in route.plan_stubs(live, 50, skip_nets={"GND"})},
                         {"A", "B", "EN"})
        self.assertEqual({c["signal"] for c in route.plan_stubs(live, 50, only_parts=["C*"])},
                         {"GND", "EN"})
        self.assertEqual([c["signal"] for c in route.plan_stubs(live, 50, nets=["E*"])], ["EN"])

    def test_layer_choice(self):
        live = make_live()
        live["airwires"][0]["layers"] = [304]          # A connects only on the bottom
        live["airwires"][1]["layers"] = []             # B has no common outer layer
        live["airwires"][2]["layers"] = [1, 304]
        by = lambda plan: {(c["signal"], c["start"], c["end"]): c["layer"] for c in plan}
        auto = by(route.plan_stubs(live, 50))
        self.assertEqual(auto[("A", "U1.1", "R1.2")], 304)
        self.assertNotIn(("B", "U1.2", "R2.1"), auto)
        self.assertEqual(auto[("GND", "U1.3", "C1.1")], 1)
        bottom = by(route.plan_stubs(live, 50, layer="bottom"))
        self.assertEqual(set(bottom.values()), {304})
        self.assertEqual(len(bottom), 2)

    def test_zero_length_airwires_are_left_alone(self):
        live = make_live()
        live["airwires"][0]["length"] = 0.0
        self.assertNotIn("A", {c["signal"] for c in route.plan_stubs(live, 50)})

    def test_styles(self):
        self.assertEqual(route.plan_stubs(make_live(), 5)[0]["styles"], [route.STRAIGHT])
        plan = route.plan_stubs(make_live(), 5, styles=route.BEND_STYLES)
        self.assertEqual(plan[0]["styles"][0], route.STRAIGHT)
        self.assertEqual(sorted(plan[0]["styles"]), [0, 1, 2, 3, 4])


class Ripup(unittest.TestCase):
    def test_names_are_validated_and_never_empty(self):
        for bad in ("", "A;B", "A B", "(1 2)", "A'"):
            with self.assertRaises(ValueError):
                route.ripup(FakeBridge(), [bad])

    def test_command_names_the_signals(self):
        b = FakeBridge([{"doc": {"name": "x"}, "command": [], "before": {}, "after": {},
                         "airwires": 0}])
        route.ripup(b, ["OUT", "LED_A"], expect_doc="steinmetz")
        self.assertIn("['OUT', 'LED_A']", b.scripts[0])
        self.assertIn("'RIPUP ' + ' '.join(names) + ';'", b.scripts[0])
        self.assertIn("_expect('steinmetz')", b.scripts[0])


class FusionSide(unittest.TestCase):
    """Run the real Fusion-side routing script against the in-memory fake."""

    def run_script(self, board, plan, width=0.0):
        saved = {k: sys.modules.get(k) for k in ("adsk", "adsk.core", "adsk.electron")}
        sys.modules.update(fake_fusion.install(board))
        try:
            src = (bridge.API_PRELUDE + boardapi._HELPERS
                   + route._ROUTE_SCRIPT.replace("__PLAN__", repr(plan))
                   .replace("__WIDTH__", repr(float(width))))
            ns, out = {}, []
            ns["print"] = out.append
            exec(compile(src, "<route script>", "exec"), ns)
            ns["run"](None)
        finally:
            for k, v in saved.items():
                if v is None:
                    sys.modules.pop(k, None)
                else:
                    sys.modules[k] = v
        text = out[-1]
        return json.loads(text.split(bridge._JSON_START)[1].split(bridge._JSON_END)[0])

    def plan(self, board, styles):
        cands = []
        for s in board._signals:
            for a in s._airwires:
                mm = lambda v: v / fake_fusion.IU
                cands.append({"signal": s.name, "x1": mm(a.startPoint.x),
                              "y1": mm(a.startPoint.y), "x2": mm(a.endPoint.x),
                              "y2": mm(a.endPoint.y), "start": "a", "end": "b",
                              "length": 1.0, "layer": 1, "styles": styles})
        return cands

    def test_clean_route_is_kept(self):
        board = fake_fusion.Board()
        s = board.add_signal("A", [((0, 0), (4, 0))])
        res = self.run_script(board, self.plan(board, [0]))
        self.assertTrue(res["results"][0]["kept"])
        self.assertEqual(res["results"][0]["routed_length"], 4.0)
        self.assertEqual((res["airwires_before"], res["airwires_after"]), (1, 0))
        self.assertEqual((res["errors_before"], res["errors_after"]), (0, 0))
        self.assertEqual(len(s._wires), 1)
        self.assertEqual(board.commands, [])               # nothing ripped up
        self.assertIsNone(res["abort"])

    def test_failed_route_is_ripped_up_and_board_restored(self):
        board = fake_fusion.Board()
        s = board.add_signal("A", [((0, 0), (4, 0))])
        g = board.add_signal("GND", [], pour=True)
        board.obstacles = [(2, 0)]                          # a pad in the straight path
        res = self.run_script(board, self.plan(board, [0]))
        r = res["results"][0]
        self.assertFalse(r["kept"])
        self.assertEqual(r["attempts"][0]["new_errors"][0]["description"], "Overlap")
        self.assertTrue(r["attempts"][0]["rolled_back"])
        self.assertEqual(s._wires, [])                      # copper is gone again
        self.assertEqual(board.commands, ["RIPUP (2.00000mm 0.00000mm);"])
        self.assertEqual((res["airwires_before"], res["airwires_after"]), (1, 1))
        self.assertEqual(res["errors_after"], 0)
        self.assertTrue(g._pours[0].fillVisible)            # RIPUP un-filled it; refilled
        self.assertEqual(res["pours_refilled"], 1)

    def test_next_bend_style_is_tried_after_a_rollback(self):
        board = fake_fusion.Board()
        s = board.add_signal("A", [((0, 0), (4, 3))])
        board.obstacles = [(2, 1.5)]                        # on the diagonal only
        res = self.run_script(board, self.plan(board, [0, 1, 2]))
        r = res["results"][0]
        self.assertTrue(r["kept"])
        self.assertEqual(r["style"], 1)
        self.assertEqual(r["wires"], 2)
        self.assertEqual(r["routed_length"], 7.0)
        self.assertEqual(len(r["attempts"]), 1)             # the straight try
        self.assertEqual(len(s._wires), 2)
        self.assertEqual(board.route_calls, [("A", 0), ("A", 1)])

    def test_preexisting_and_approved_errors_do_not_block(self):
        board = fake_fusion.Board()
        board.add_signal("A", [((0, 0), (4, 0))])
        board.preexisting = [(30, 30, 0), (31, 31, 2)]      # one active, one approved
        res = self.run_script(board, self.plan(board, [0]))
        self.assertTrue(res["results"][0]["kept"])
        self.assertEqual((res["errors_before"], res["errors_after"]), (1, 1))

    def test_one_bad_net_does_not_stop_the_others(self):
        board = fake_fusion.Board()
        board.add_signal("A", [((0, 0), (4, 0))])
        board.add_signal("B", [((0, 5), (4, 5))])
        board.obstacles = [(2, 0)]
        res = self.run_script(board, self.plan(board, [0]))
        self.assertEqual([r["kept"] for r in res["results"]], [False, True])
        self.assertEqual(route.summarize(res)["kept"], 1)
        self.assertEqual(route.summarize(res)["rollbacks"], 1)

    def test_refused_route_is_reported_not_fatal(self):
        board = fake_fusion.Board()
        board.add_signal("A", [((0, 0), (4, 0))])
        board.refuse_layers = {1}
        res = self.run_script(board, self.plan(board, [0]))
        r = res["results"][0]
        self.assertFalse(r["kept"])
        self.assertIn("not a copper layer", r["attempts"][0]["error"])
        self.assertEqual(route.summarize(res)["refused"], 1)

    def test_unconfirmed_rollback_stops_the_run(self):
        board = fake_fusion.Board()
        board.add_signal("A", [((0, 0), (4, 0))])
        board.add_signal("B", [((0, 5), (4, 5))])
        board.obstacles = [(2, 0)]
        board.ripup_works = False                           # RIPUP reports success, removes nothing
        res = self.run_script(board, self.plan(board, [0]))
        self.assertIn("did not restore", res["abort"])
        self.assertEqual(len(res["results"]), 1)            # B was never attempted
        self.assertEqual(board.route_calls, [("A", 0)])

    def test_stale_plan_entry_is_skipped(self):
        board = fake_fusion.Board()
        board.add_signal("A", [((0, 0), (4, 0))])
        plan = self.plan(board, [0])
        plan[0]["x2"] = 9.0                                 # no such airwire any more
        res = self.run_script(board, plan)
        self.assertEqual(res["results"][0]["skipped"], "airwire no longer present")
        self.assertEqual(board.route_calls, [])

    def test_same_airwire_is_never_routed_twice(self):
        board = fake_fusion.Board()
        s = board.add_signal("A", [((0, 0), (4, 0))])
        plan = self.plan(board, [0]) * 2                    # duplicated plan entry
        res = self.run_script(board, plan)
        self.assertEqual([r["kept"] for r in res["results"]], [True, False])
        self.assertEqual(res["results"][1]["skipped"], "airwire no longer present")
        self.assertEqual(len(s._wires), 1)


class Paths(unittest.TestCase):
    PATH = {"signal": "A", "layer": "top",
            "steps": [[0, 0], [2, 0], {"layer": "bottom", "drill": 0.4}, [2, 3],
                      {"layer": "top"}, [4, 3]]}

    def test_plan_paths_normalizes_and_measures(self):
        (p,) = route.plan_paths([self.PATH], make_live())
        self.assertEqual(p["length"], 7.0)
        self.assertEqual((p["start"], p["end"]), ("(0,0)", "(4,3)"))
        self.assertEqual(p["steps"][2], {"layer": "bottom", "drill": 0.4, "diameter": 0.0})
        self.assertEqual(p["styles"], [route.PATH])

    def test_plan_paths_rejects_bad_input(self):
        live = make_live()
        bad = [
            {"signal": "NOPE", "steps": [[0, 0], [1, 0]]},
            {"signal": "A", "steps": [[0, 0]]},
            {"signal": "A", "steps": [{"layer": "top"}, [1, 0]]},
            {"signal": "A", "steps": [[0, 0], [0, 0]]},
            {"signal": "A", "steps": [[0, 0], [1, 0], {"layer": "bottom"}]},
            {"signal": "A", "steps": [[0, 0], "x"]},
            {"signal": "A", "steps": [[0, 0], {"layer": "bottom"}]},
        ]
        for p in bad:
            with self.assertRaises(ValueError, msg=repr(p)):
                route.plan_paths([p], live)

    def run_paths(self, board, paths):
        live = {"signals": {s.name: {} for s in board._signals}}
        return FusionSide.run_script(self, board, route.plan_paths(paths, live))

    def test_clean_path_with_vias_is_kept(self):
        board = fake_fusion.Board()
        s = board.add_signal("A", [])
        res = self.run_paths(board, [self.PATH])
        r = res["results"][0]
        self.assertTrue(r["kept"])
        self.assertEqual((r["wires"], r["vias"], r["routed_length"]), (3, 2, 7.0))
        self.assertEqual([w.layer for w in s._wires], [1, 304, 1])
        self.assertEqual(len(s._vias), 2)

    def test_failed_path_is_removed_with_its_vias(self):
        board = fake_fusion.Board()
        s = board.add_signal("A", [])
        board.obstacles = [(2, 1.5)]                        # under the bottom segment
        res = self.run_paths(board, [self.PATH])
        r = res["results"][0]
        self.assertFalse(r["kept"])
        self.assertTrue(r["attempts"][0]["rolled_back"])
        self.assertEqual(r["attempts"][0]["new_errors"][0]["x"], 2.0)
        self.assertEqual((s._wires, s._vias), ([], []))
        self.assertEqual(len(board.commands), 3)            # one RIPUP per wire
        self.assertIsNone(res["abort"])


class Rounds(unittest.TestCase):
    def reply(self, plan, kept, before, after):
        results = [dict(c, kept=k, attempts=[] if k else [{"style": 0, "rolled_back": True,
                                                         "new_errors": []}],
                        **({"routed_length": c["length"], "style": 0, "wires": 1} if k else {}))
                   for c, k in zip(plan, kept)]
        return {"doc": {"name": "steinmetz-test"}, "results": results, "abort": None,
                "airwires_before": before, "airwires_after": after, "errors_before": 0,
                "errors_after": 0, "drc_runs": len(plan) + 2, "pours_refilled": 0,
                "seconds": 0.1}

    def test_replans_and_does_not_retry_failures(self):
        live1 = make_live()
        planner = lambda live: route.plan_stubs(live, 5.0)
        plan1 = planner(live1)                       # A, B, GND(U1.3-C1.1)
        live2 = make_live()
        live2["airwires"] = [a for a in live2["airwires"] if a["signal"] != "A"]
        # GND's remaining airwire now ends on the new copper and got short enough
        live2["airwires"][2].update(x2=9.0, y2=9.5, end=None, length=1.118)
        plan2_expected = [c for c in planner(live2) if c["signal"] == "GND"
                          and c["end"] is None]
        live3 = make_live()
        live3["airwires"] = [a for a in live3["airwires"] if a["signal"] == "B"]
        b = FakeBridge([live1, self.reply(plan1, [True, False, True], 5, 3),
                        live2, self.reply(plan2_expected, [True], 3, 2),
                        live3])
        res = route.route_rounds(b, planner, expect_doc="steinmetz")
        self.assertEqual(res["rounds"], 2)
        self.assertEqual([(r["signal"], r["kept"], r["round"]) for r in res["results"]],
                         [("A", True, 1), ("B", False, 1), ("GND", True, 1), ("GND", True, 2)])
        self.assertEqual((res["airwires_before"], res["airwires_after"]), (5, 2))
        self.assertEqual(res["drc_runs"], 5 + 3)
        # round 2's plan left out B (already failed) and the stale GND entry
        self.assertIn(repr(plan2_expected), b.scripts[3])
        self.assertEqual(len(b.scripts), 5)          # live, route, live, route, live
        self.assertEqual(route.summarize(res)["kept"], 3)

    def test_nothing_to_route(self):
        live = make_live()
        b = FakeBridge([live])
        res = route.route_rounds(b, lambda l: [])
        self.assertEqual((res["results"], res["rounds"], res["airwires_after"]), ([], 0, 5))

    def test_a_round_that_keeps_nothing_ends_the_loop(self):
        live = make_live()
        planner = lambda l: route.plan_stubs(l, 5.0, nets=["A"])
        plan = planner(live)
        b = FakeBridge([live, self.reply(plan, [False], 5, 5)])
        res = route.route_rounds(b, planner)
        self.assertEqual(res["rounds"], 1)
        self.assertEqual(len(b.scripts), 2)


class RouteStubsCall(unittest.TestCase):
    def test_script_carries_plan_width_and_guard(self):
        b = FakeBridge([{"results": [], "abort": None}])
        plan = route.plan_stubs(make_live(), 5)
        route.route_stubs(b, plan, width=0.3, expect_doc="steinmetz")
        self.assertIn(repr(plan), b.scripts[0])
        self.assertIn("_iu(0.3)", b.scripts[0])
        self.assertIn("_expect('steinmetz')", b.scripts[0])


if __name__ == "__main__":
    unittest.main()
