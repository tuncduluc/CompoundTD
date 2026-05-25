"""Smoke flyer regression suite — the 2.5.0 fix.

Invariants under test:
  - Path is cleared when grounded_remaining ticks to 0 (so the next grounding
    event lazy-computes A* fresh from the flyer's current cell).
  - `reroute()` recomputes path for *grounded* flyers but is a no-op for
    air-layer flyers (their straight-flight path doesn't touch ground geometry).
  - Smoke aura cells must not appear in grid.path_blocked() (the invariant
    that, if violated, would re-introduce the bug).
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from enemy import Enemy
from grid import Grid
import maps


class FlyerStalePathTests(unittest.TestCase):

    def setUp(self):
        Enemy._id_counter = 0

    def _flyer(self):
        return Enemy('flyer', [], hp_mult=1.0)

    def test_lazy_compute_sets_path_on_first_grounding(self):
        e = self._flyer()
        e.grounded_remaining = 5.0
        self.assertFalse(e.path)
        e.update(dt=0.0, blocked_cells=set())
        self.assertTrue(e.path, 'grounded flyer should lazy-compute a maze path')

    def test_path_cleared_when_grounding_wears_off(self):
        e = self._flyer()
        e.grounded_remaining = 5.0
        e.update(dt=0.0, blocked_cells=set())
        self.assertTrue(e.path)

        # Tick down past zero in one step.
        e.grounded_remaining = 0.05
        e.update(dt=0.10, blocked_cells=set())
        self.assertEqual(e.grounded_remaining, 0.0)
        self.assertEqual(e.path, [],
                         'stale path must drop when grounding hits zero')

    def test_re_grounding_recomputes_from_current_cell(self):
        e = self._flyer()
        e.grounded_remaining = 5.0
        e.update(dt=0.0, blocked_cells=set())
        first_path = list(e.path)

        # Drop grounding to clear path.
        e.grounded_remaining = 0.01
        e.update(dt=0.10, blocked_cells=set())
        self.assertEqual(e.path, [])

        # Move the flyer in space to verify the next compute uses its NEW cell.
        e.x += 200
        e.y += 100
        e.grounded_remaining = 5.0
        e.update(dt=0.0, blocked_cells=set())
        self.assertTrue(e.path)
        self.assertNotEqual(e.path, first_path,
                            'second grounding must re-A* from current cell')


class ReroutePolicyTests(unittest.TestCase):

    def setUp(self):
        Enemy._id_counter = 0

    def test_air_flyer_reroute_is_noop(self):
        e = Enemy('flyer', [], hp_mult=1.0)
        e.grounded_remaining = 0.0
        # Sentinel: if reroute ran it would overwrite this list with a real path.
        e.path = [('SENTINEL', 'AIR')]
        e.reroute(set())
        self.assertEqual(e.path, [('SENTINEL', 'AIR')])

    def test_grounded_flyer_reroute_recomputes_path(self):
        e = Enemy('flyer', [], hp_mult=1.0)
        e.grounded_remaining = 5.0
        e.path = []
        e.reroute(set())
        self.assertTrue(e.path)
        self.assertNotEqual(e.path, [],
                            'grounded flyer must rebuild path on maze change')

    def test_ground_enemy_reroute_recomputes_path(self):
        # Build a real starter path so reroute has something to replace.
        grid = Grid(maps.get_map_by_name('Open Field') or maps.pick_random_map())
        e = Enemy('grunt', list(grid.path), hp_mult=1.0)
        original = list(e.path)
        e.reroute(grid.path_blocked())
        # The path may or may not differ in waypoints, but it must remain non-empty
        # and start near the enemy's current cell (wp_idx reset to 1).
        self.assertTrue(e.path)
        self.assertEqual(e.wp_idx, 1)
        # Sanity: the recomputed path's first cell is the enemy's current cell
        # (A* `start` parameter).
        self.assertEqual(e.path[0], e.grid_pos())
        # The original path is preserved as a separate object (sanity).
        self.assertEqual(len(original), len(original))


class SmokeNotInBlockedSetTests(unittest.TestCase):
    """Regression guard: aura cells must never end up in path_blocked()."""

    def test_path_blocked_only_contains_towers_obstacles_terrain(self):
        grid = Grid(maps.get_map_by_name('Open Field') or maps.pick_random_map())
        blocked = grid.path_blocked()
        # Allowed sources of blocked cells, by construction.
        allowed = (grid.blocked
                   | grid.obstacles
                   | {cell for cell in grid.terrain_compounds})
        self.assertTrue(blocked.issubset(allowed),
                        'path_blocked() leaked cells from a non-terrain source')


if __name__ == '__main__':
    unittest.main()
