import contextlib
import io
import unittest
from unittest.mock import patch

from tests.fakes import make_board, make_live
from scripts.compare_placement import fanout
import anneal
import place
import strategies


class Annealing(unittest.TestCase):
    def test_offboard_is_a_real_seeded_start(self):
        board, refs, specs = fanout(4)
        board.by_name()["C1"].mirror = True
        p = place.Placer(board, [], .1, 1, only=refs + ["U1"], grid_step=.05)
        original = p.orig.copy()

        def trial(seed):
            frames = []
            result = anneal.anneal(p, steps=800, seed=seed, targets=anneal.pairs(p, specs),
                                    offboard=True, observe=frames.append)
            strategies.validate(p, *result)
            return frames

        frames = trial(42)
        self.assertEqual(frames, trial(42))
        self.assertNotEqual(frames[0].centers, trial(7)[0].centers)
        self.assertEqual(frames[0].phase, "Off board")
        n = len(p.movable)
        self.assertEqual(frames[n+1].phase, "Initial")
        self.assertEqual(frames[n+1].centers, frames[n].centers)
        for k, f in enumerate(frames[:n+1]):
            self.assertAlmostEqual(f.wire, p.airwire(f.centers, f.rotations))
            outside = 0
            for i in p.movable:
                box = p._bbox(i, f.centers[i], f.rotations)
                if not anneal._overlap(box, p.b.outline, 0):
                    outside += 1
            self.assertEqual(outside, n-k)
            if k:
                changed = [i for i in p.movable if f.centers[i] != frames[k-1].centers[i]]
                self.assertEqual(len(changed), 1)
        for frame in frames:
            for i in p.anchors:
                self.assertEqual(frame.centers[i], original[i])
            self.assertEqual(frame.rotations[board.by_name()["C1"].object_id], 0)
        self.assertEqual(original, p.orig)
        with self.assertRaisesRegex(ValueError, "unrestricted"):
            anneal.anneal(p, offboard=True, max_disp=1)

    def test_seeded_frames_and_incremental_wire_cost(self):
        board, refs, specs = fanout(4)
        p = place.Placer(board, [], .1, 1, only=refs + ["U1"], grid_step=.05)
        orig = p.orig.copy()
        frames = []
        targets = anneal.pairs(p, specs)
        result = anneal.anneal(p, seed=123, steps=2500, targets=targets, observe=frames.append)
        self.assertEqual(result, anneal.anneal(p, seed=123, steps=2500, targets=targets))
        self.assertEqual(frames[-1].phase, "Best legal")
        self.assertEqual(frames[-1].overlap, 0)
        self.assertEqual(result, (frames[-1].centers, frames[-1].rotations))
        self.assertGreater(frames[-1].accepted, 0)
        self.assertTrue(any(f.overlap > 0 for f in frames))
        self.assertTrue(any(f.wire > prev.wire for f, prev in zip(frames[1:], frames)))
        for f in frames:
            self.assertAlmostEqual(f.wire, p.airwire(f.centers, f.rotations))
            for i in p.anchors:
                self.assertEqual(f.centers[i], orig[i])
        frames[-1].centers.clear()
        strategies.validate(p, *result)
        self.assertEqual(orig, p.orig)
        self.assertEqual(orig, {i: (e.x, e.y) for i, e in board.elements.items()})

    def test_bounds_locks_and_mirror(self):
        board, refs, _ = fanout(4)
        cap = board.by_name()["C1"]
        cap.mirror = True
        p = place.Placer(board, [], .1, 1, only=refs, locked={"R1"}, grid_step=.05)
        frames = []
        result = anneal.anneal(p, steps=700, max_disp=1, observe=frames.append)
        strategies.validate(p, *result, 1)
        locked = board.by_name()["R1"].object_id
        for f in frames:
            self.assertEqual(f.centers[locked], p.orig[locked])
            self.assertEqual(f.rotations[cap.object_id], 0)
            for i in p.movable:
                self.assertEqual(f.centers[i], p._snap(f.centers[i]))

    def test_reject_impossible_keepout_and_bad_pairs(self):
        board, _, _ = fanout(4)
        p = place.Placer(board, [], .1, 1, only=["C1"], grid_step=.05)
        for spec in (["C1=C1"], ["C1=J2"], ["C1=U1"]*2, ["J1=C1"], ["C1=UNKNOWN"]):
            with self.subTest(spec=spec), self.assertRaises(ValueError):
                anneal.pairs(p, spec)
        with self.assertRaisesRegex(ValueError, "no legal"):
            anneal.anneal(p, steps=10, keepouts=[board.outline], max_disp=0, angle_step=360)
        with self.assertRaises(ValueError):
            anneal.anneal(p, steps=0)

    def test_cli_dry_run(self):
        args = ["place", "--nogrid", "--only", "R1", "--clearance", ".1", "--strategy",
                "anneal", "--dry-run", "--steps", "300", "--seed", "11", "--refine-only"]
        with patch("sys.argv", args), patch("place.FusionBridge") as bridge, \
                patch("place._read_live", return_value=make_live()), \
                patch("place.read_board", return_value=make_board()), \
                patch("place.drc_mod.check") as drc, \
                contextlib.redirect_stdout(io.StringIO()) as out:
            place.main()
        drc.assert_not_called()
        bridge.return_value.connect.return_value.run_eagle_batch.assert_not_called()
        self.assertIn("Dry run", out.getvalue())
        self.assertIn("300 trials, seed 11", out.getvalue())
