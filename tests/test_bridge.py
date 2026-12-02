import unittest

from tests.fakes import FakeBridge, fake_adsk

import bridge


class RunJson(unittest.TestCase):
    def test_returns_emitted_object(self):
        b = FakeBridge([{"a": 1}])
        self.assertEqual(b.run_json("def run(_context):\n    _emit({'a': 1})\n"), {"a": 1})
        self.assertTrue(b.scripts[0].startswith(bridge.API_PRELUDE))

    def test_takes_the_last_marker_pair(self):
        # after a handler crash Fusion prepends the crashed script's stdout
        stale = bridge._JSON_START + '{"stale": true}' + bridge._JSON_END
        fresh = bridge._JSON_START + '{"fresh": true}' + bridge._JSON_END
        b = FakeBridge([stale + "\nnoise\n" + fresh + "\n"])
        self.assertEqual(b.run_json("def run(_context):\n    pass\n"), {"fresh": True})

    def test_no_markers_raises(self):
        b = FakeBridge(["plain output"])
        with self.assertRaises(bridge.FusionError):
            b.run_json("def run(_context):\n    pass\n")

    def test_expect_doc_guard_is_injected_before_the_body(self):
        b = FakeBridge([{}])
        b.run_json("def run(_context):\n    _emit({})\n", expect_doc="steinmetz")
        s = b.scripts[0]
        self.assertIn("_expect('steinmetz')", s)
        self.assertLess(s.index("_expect('steinmetz')"), s.index("def run(_context)"))
        b = FakeBridge([{}])
        b.run_json("def run(_context):\n    _emit({})\n")
        self.assertNotIn("\n_expect(", b.scripts[0].replace("def _expect(", ""))

    def test_api_features(self):
        b = FakeBridge([{"Board.runDrc": True, "Nope": False}])
        self.assertEqual(b.api_features(["Board.runDrc", "Nope"]),
                         {"Board.runDrc": True, "Nope": False})

    def test_active_document(self):
        b = FakeBridge([{"name": "x", "type": "BoardDocument", "modified": False,
                         "version": "v"}])
        self.assertEqual(b.active_document()["name"], "x")


class Prelude(unittest.TestCase):
    def setUp(self):
        import sys
        self._saved = {k: sys.modules.get(k) for k in ("adsk", "adsk.core", "adsk.electron")}
        sys.modules.update(fake_adsk())
        self.ns = {}
        exec(compile(bridge.API_PRELUDE, "<prelude>", "exec"), self.ns)

    def tearDown(self):
        import sys
        for k, v in self._saved.items():
            if v is None:
                sys.modules.pop(k, None)
            else:
                sys.modules[k] = v

    def test_units_are_320000_per_mm_and_integers(self):
        self.assertEqual(bridge.IU_PER_MM, 320000)
        self.assertEqual(self.ns["_iu"](1.0), 320000)
        self.assertIsInstance(self.ns["_iu"](0.1), int)
        self.assertEqual(self.ns["_iu"](0.1), 32000)
        self.assertEqual(self.ns["_mm"](160000), 0.5)

    def test_expect_refuses_another_document(self):
        self.ns["_expect"]("steinmetz")          # fake doc is steinmetz-test
        self.ns["_expect"]("STEINMETZ")          # case-insensitive
        with self.assertRaises(RuntimeError) as cm:
            self.ns["_expect"]("comet")
        self.assertIn("nothing was changed", str(cm.exception))

    def test_board_guard_names_the_wrong_editor(self):
        self.ns["_E"].Board = type("Board", (), {"cast": staticmethod(lambda p: None)})
        with self.assertRaises(RuntimeError) as cm:
            self.ns["_board"]()
        self.assertIn("not a board editor", str(cm.exception))


class Commands(unittest.TestCase):
    def test_run_eagle_batch_terminates_every_command(self):
        res = {"success": True, "rolledBack": False, "drawing": "Board",
               "results": [{"command": "GRID MM;", "status": 0, "messages": []},
                           {"command": "MOVE R1 (1 2);", "status": 2,
                            "messages": ["refused"]}]}
        b = FakeBridge(["__CMD_START__" + __import__("json").dumps(res) + "__CMD_END__"])
        out = b.run_eagle_batch(["MOVE R1 (1 2)"], grid="MM")
        self.assertIn("['GRID MM;', 'MOVE R1 (1 2);']", b.scripts[0])
        self.assertEqual(out["message"], "ran 2 command(s), 1 failed")


if __name__ == "__main__":
    unittest.main()
