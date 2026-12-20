import contextlib
import hashlib
import io
import tempfile
import unittest
from pathlib import Path

from scripts.compare_placement import eagle_model
from scripts.fetch_eagle import fetch


class EagleFixtures(unittest.TestCase):
    def test_cached_model_preserves_offset_mirror_and_unique_contacts(self):
        xml = b"""<eagle><drawing><board>
        <plain><wire layer="20" x1="-2" x2="28" y1="1" y2="16"/></plain>
        <libraries><library name="l"><packages><package name="r">
          <smd name="A" x="1" y="2" dx="1" dy="1"/>
        </package></packages></library></libraries>
        <elements>
          <element name="R1" x="6" y="8" library="l" package="r" rot="MR0"/>
          <element name="R2" x="12" y="8" library="l" package="r"/>
        </elements>
        <signals><signal name="net">
          <contactref element="R1" pad="A"/><contactref element="R1" pad="A"/>
          <contactref element="R2" pad="A"/>
        </signal></signals></board></drawing></eagle>"""
        row = dict(id="mini", sha256=hashlib.sha256(xml).hexdigest(),
                   elements=2, with_pads=2, nets=1)
        with tempfile.TemporaryDirectory() as folder, contextlib.redirect_stdout(io.StringIO()):
            path = Path(folder) / "mini.brd"
            path.write_bytes(xml)
            b = eagle_model(fetch(row, path.parent).find("drawing/board"))
            self.assertEqual(b.outline, (-2, 1, 28, 16))
            self.assertTrue(b.elements[1].mirror)
            self.assertEqual([(p.x, p.y) for p in b.pads], [(5, 10), (13, 10)])
            bad = xml.replace(b'pad="A"', b'pad="B"')
            path.write_bytes(bad)
            with self.assertRaisesRegex(ValueError, "Checksum"):
                fetch(row, path.parent)
            self.assertEqual(path.read_bytes(), bad)
            row["sha256"] = hashlib.sha256(bad).hexdigest()
            with self.assertRaisesRegex(ValueError, "Unresolved"):
                fetch(row, path.parent)
