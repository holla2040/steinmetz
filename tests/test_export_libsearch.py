import os
import tempfile
import unittest

from tests.fakes import FakeBridge

import bridge
import export
import libsearch

DOC = {"name": "steinmetz-test", "type": "BoardDocument", "modified": False, "version": "t"}


class Export(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.job = os.path.join(self.tmp.name, "job.cam")
        open(self.job, "w").close()
        self.out = os.path.join(self.tmp.name, "out")

    def tearDown(self):
        self.tmp.cleanup()

    def st(self, modified):
        return {"doc": DOC, "modified": modified, "schematic": True, "saved_once": True}

    def test_cam_refuses_a_modified_board_and_runs_nothing(self):
        b = FakeBridge([self.st(True)])
        with self.assertRaises(bridge.FusionError) as cm:
            export.export_cam(b, self.out, self.job)
        self.assertIn("unsaved changes", str(cm.exception))
        self.assertEqual(len(b.scripts), 1)                 # only the status read
        self.assertFalse(os.path.exists(self.out))

    def test_cam_allow_stale_exports_and_says_so(self):
        b = FakeBridge([self.st(True), {"doc": DOC, "stale": True, "files": []}])
        res = export.export_cam(b, self.out, self.job, allow_stale=True)
        self.assertTrue(res["stale"])
        self.assertIn("executeCamExport", b.scripts[1])

    def test_cam_on_a_saved_board(self):
        b = FakeBridge([self.st(False), {"doc": DOC, "stale": False, "files": []}])
        export.export_cam(b, self.out, self.job, expect_doc="steinmetz")
        self.assertIn(repr(self.job), b.scripts[1])
        self.assertIn("o.outputFolder", b.scripts[1])
        self.assertTrue(os.path.isdir(self.out))

    def test_cam_needs_an_existing_job_file(self):
        with self.assertRaises(bridge.FusionError):
            export.export_cam(FakeBridge(), self.out, os.path.join(self.tmp.name, "no.cam"))

    def test_nothing_ever_saves(self):
        b = FakeBridge([self.st(False), {"doc": DOC, "stale": False, "files": []},
                        {"doc": DOC, "files": [], "skipped": []}, self.st(False)])
        export.export_cam(b, self.out, self.job)
        export.export_pdf(b, self.out)
        export.status(b)
        for s in b.scripts:
            body = s[len(bridge.API_PRELUDE):]
            self.assertNotIn(".save(", body)
            self.assertNotIn("saveAs", body)


class LibSearch(unittest.TestCase):
    def test_empty_search_is_refused(self):
        with self.assertRaises(ValueError):
            libsearch.search(FakeBridge())
        with self.assertRaises(ValueError):
            libsearch.search(FakeBridge(), "R", limit=501)

    def test_search_script(self):
        b = FakeBridge([{"total": 0, "sql": "", "warnings": [], "hits": []}])
        libsearch.search(b, "LED", value="10k", package="*0603*", in_design=True)
        s = b.scripts[0]
        self.assertIn("createSearchInput('LED')", s)
        self.assertIn("si.inDesign = design", s)
        self.assertIn("saved at least once", s)

    def test_query(self):
        b = FakeBridge([{"columns": ["a"], "rows": [["1"]], "truncated": False}])
        self.assertEqual(libsearch.query(b, "SELECT 1")["rows"], [["1"]])
        self.assertIn("executeQuery('SELECT 1', 200)", b.scripts[0])


if __name__ == "__main__":
    unittest.main()
