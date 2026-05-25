"""Draft screen — pool selection, reroll exclusion rules, take semantics.

Reroll spec (locked 2026-05-23):
  - 1 reroll per draft (REROLLS_PER_DRAFT)
  - acts on a single, player-selected slot
  - redraw excludes the other shown slots AND the just-shown element
  - degenerates safely when the candidate set is empty
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

os.environ.setdefault('SDL_VIDEODRIVER', 'dummy')
import pygame
pygame.init()
pygame.display.set_mode((1, 1))

import constants as C
from ui_screens.draft import DraftScreen


class DraftScreenTests(unittest.TestCase):

    def _new(self, pool):
        return DraftScreen(list(pool), wave_just_cleared=2)

    def test_offered_set_is_subset_of_pool_with_no_duplicates(self):
        ds = self._new(['O', 'C', 'Na', 'Fe'])
        self.assertEqual(len(ds.offered), C.DRAFT_OFFER_SIZE)
        self.assertEqual(len(set(ds.offered)), len(ds.offered))
        self.assertTrue(set(ds.offered).issubset({'O', 'C', 'Na', 'Fe'}))

    def test_offer_size_collapses_when_pool_smaller_than_offer(self):
        ds = self._new(['O'])
        self.assertEqual(ds.offer_n, 1)
        self.assertEqual(ds.offered, ['O'])

    def test_reroll_redraws_only_selected_slot(self):
        ds = self._new(['O', 'C', 'Na', 'Fe'])
        ds.selected_idx = 1
        before = list(ds.offered)
        ds._do_reroll()
        self.assertEqual(ds.offered[0], before[0])
        self.assertEqual(ds.offered[2], before[2])

    def test_reroll_excludes_previously_shown_element(self):
        # Force REROLL_EXCLUDES_PREVIOUS in effect (default config).
        self.assertTrue(C.REROLL_EXCLUDES_PREVIOUS)
        ds = self._new(['O', 'C', 'Na', 'Fe'])
        ds.selected_idx = 0
        previous = ds.offered[0]
        ds._do_reroll()
        self.assertNotEqual(ds.offered[0], previous)

    def test_reroll_excludes_other_shown_slots(self):
        ds = self._new(['O', 'C', 'Na', 'Fe'])
        ds.selected_idx = 0
        other_shown = {ds.offered[1], ds.offered[2]}
        ds._do_reroll()
        self.assertNotIn(ds.offered[0], other_shown)

    def test_reroll_consumed_after_one_use(self):
        ds = self._new(['O', 'C', 'Na', 'Fe'])
        ds.selected_idx = 0
        ds._do_reroll()
        self.assertEqual(ds.rerolls_left, 0)
        slot0_after_first = ds.offered[0]
        ds._do_reroll()   # no-op
        self.assertEqual(ds.offered[0], slot0_after_first)
        self.assertEqual(ds.rerolls_left, 0)

    def test_reroll_noop_when_no_slot_selected(self):
        ds = self._new(['O', 'C', 'Na', 'Fe'])
        before = list(ds.offered)
        ds._do_reroll()
        self.assertEqual(ds.offered, before)
        self.assertEqual(ds.rerolls_left, C.REROLLS_PER_DRAFT)

    def test_reroll_safe_when_candidates_empty(self):
        # Pool of 3, all shown, slot-exclude rule + previous-exclude makes
        # the candidate set empty — reroll should no-op, not crash.
        ds = self._new(['O', 'C', 'Na'])
        ds.selected_idx = 0
        before = list(ds.offered)
        ds._do_reroll()
        self.assertEqual(ds.offered, before)
        # Reroll didn't apply, so the count stays available.
        self.assertEqual(ds.rerolls_left, C.REROLLS_PER_DRAFT)

    def test_take_requires_selection(self):
        ds = self._new(['O', 'C', 'Na', 'Fe'])
        self.assertFalse(ds._try_take())
        self.assertIsNone(ds.picked)
        self.assertFalse(ds.done)

    def test_take_commits_selected_element(self):
        ds = self._new(['O', 'C', 'Na', 'Fe'])
        ds.selected_idx = 1
        self.assertTrue(ds._try_take())
        self.assertEqual(ds.picked, ds.offered[1])
        self.assertTrue(ds.done)


if __name__ == '__main__':
    unittest.main()
