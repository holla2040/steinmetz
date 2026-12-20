import unittest
import xml.etree.ElementTree as ET
from types import SimpleNamespace

from scripts.anneal_boards import FixturePlacer, FIXTURES, MANIFEST, body_box, unrouted
from scripts.compare_placement import fanout
import anneal


class BoardTrials(unittest.TestCase):
    def test_every_fixture_has_an_explicit_lock_list(self):
        self.assertEqual(set(FIXTURES), {r["id"] for r in MANIFEST})
        for title, locks in FIXTURES.values():
            self.assertTrue(title and locks)
            self.assertEqual(len(locks.split()), len(set(locks.split())))

    def test_sides_share_drills_but_not_smd_obstacles(self):
        b, _, _ = fanout(4)
        p = FixturePlacer(b, [], .12, .35, only=["R1", "R2"], grid_step=.05)
        a, z = p.movable
        box = (1, 1, 3, 3)
        boxes = {a: box, z: box}
        p.configure({a: 1, z: 2}, [])
        self.assertEqual(p.overlap_area(boxes, {a, z}), 0)
        p.configure({a: 1, z: 2}, [(1, box)])
        self.assertEqual(p.overlap_area(boxes, {z}), 0)
        self.assertGreater(p.overlap_area(boxes, {a}), 0)
        p.configure({a: 3, z: 2}, [])
        self.assertEqual(p.overlap_area(boxes, {a, z}), anneal._overlap(box, box, .12))

    def test_copper_stroke_includes_half_width_and_padding(self):
        pkg = ET.fromstring('<package><wire layer="1" x1="0" y1="-1.016" '
                            'x2="0" y2="1.016" width="0.254"/></package>')
        b = SimpleNamespace(elements={1: SimpleNamespace(mirror=False)},
                            placement_bbox=lambda _: (-1, -1, 1, 1))
        _, low, _, high = body_box(b, 1, pkg)
        self.assertAlmostEqual(low, -1.223)
        self.assertAlmostEqual(high, 1.223)

    def test_prepare_copy_keeps_pours_and_unique_contacts(self):
        tree = ET.fromstring('<eagle><drawing><board><signals><signal><wire/><via/>'
                             '<contactref element="U1" pad="A"/><contactref element="U1" pad="A"/>'
                             '<polygon><vertex/></polygon></signal></signals></board></drawing></eagle>')
        signal = unrouted(tree).find("drawing/board/signals/signal")
        self.assertEqual([e.tag for e in signal], ["contactref", "polygon"])
