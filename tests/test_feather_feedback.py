"""Geometry checks for the Feather routing experiment. No Fusion needed."""
import unittest
from unittest.mock import patch
import xml.etree.ElementTree as ET

from scripts.feather_feedback import feather


def board():
    return ET.ElementTree(ET.fromstring(
        '<eagle><drawing><board><signals><signal name="A"/></signals></board></drawing></eagle>'
    ))


class FeedbackTests(unittest.TestCase):
    def test_split_at_branch_and_snap_off_grid_pad(self):
        tree = board()
        lines = ['A 1.02 1.02 1 2.04 1.02 1', 'A 1.53 1.02 1 1.53 2.04 1']
        with patch.object(feather, 'obstacles', return_value=[('A', 1, 1.03, 1.04, .3, .3, 0)]):
            feather.apply_paths(tree, feather.snapped_paths(tree, lines))
        wires = tree.findall('.//wire')
        ends = [(w.get('x'+i), w.get('y'+i)) for w in wires for i in ('1', '2')]
        self.assertEqual(ends.count(('1.53', '1.02')), 3)
        self.assertIn(('1.03', '1.04'), ends)
        self.assertTrue(all(w.get('width') == '0.2032' for w in wires))

    def test_through_via(self):
        tree = feather.apply_paths(board(), ['A 1 2 1 1 2 16 1 3 16'])
        self.assertEqual(tree.find('.//via').get('drill'), '0.3937')
        self.assertEqual(tree.find('.//wire').get('layer'), '16')
        with self.assertRaises(ValueError):
            feather.apply_paths(tree, ['A 1 2 1 2 2 1'])

    def test_layer_change_must_stay_in_place(self):
        with self.assertRaises(ValueError):
            feather.apply_paths(board(), ['A 1 2 1 1 3 16'])
