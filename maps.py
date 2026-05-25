"""
Map seed system. Each run picks one of N hand-authored maps.

A map is a dict:
  name      : display name
  terrain   : {(row, col): kind}   where kind in {'obstacle', 'haste'}
  start     : (row, col) entry point  (currently START_POS for all)
  end       : (row, col) exit point   (currently END_POS for all)

Phase 3 may generate or remix these. Until then: declarative data + a loader.
"""
import random
from constants import GRID_ROWS, GRID_COLS, START_POS, END_POS

# - terrain feature kinds -----------------------------------------------------
TERRAIN_OBSTACLE = 'obstacle'   # unbuildable + impassable
TERRAIN_HASTE    = 'haste'      # enemies on this tile move faster

TERRAIN_COLORS = {
    TERRAIN_OBSTACLE: (70, 60, 55),
    TERRAIN_HASTE:    (185, 80, 175),
}

# Haste buffer: speed multiplier for enemies standing on a haste tile.
HASTE_SPEED_MULT = 1.7


def _rect(terrain: dict, r0: int, c0: int, r1: int, c1: int, kind: str):
    for r in range(r0, r1 + 1):
        for c in range(c0, c1 + 1):
            if 0 <= r < GRID_ROWS and 0 <= c < GRID_COLS:
                if (r, c) != START_POS and (r, c) != END_POS:
                    terrain[(r, c)] = kind


def _map_open_field() -> dict:
    """Open layout with one obstacle cluster mid-map. Baseline reference map."""
    terrain: dict = {}
    _rect(terrain, 18, 28, 21, 31, TERRAIN_OBSTACLE)
    return {
        'name':  'Open Field',
        'terrain': terrain,
        'start': START_POS,
        'end':   END_POS,
    }


def _map_chokepoint_pass() -> dict:
    """Vertical wall splits the map with a 4-row hasted corridor."""
    terrain: dict = {}
    for r in range(0, 18):
        _rect(terrain, r, 30, r, 30, TERRAIN_OBSTACLE)
    for r in range(22, GRID_ROWS):
        _rect(terrain, r, 30, r, 30, TERRAIN_OBSTACLE)
    for r in range(18, 22):
        _rect(terrain, r, 30, r, 30, TERRAIN_HASTE)
    return {
        'name':  'Chokepoint Pass',
        'terrain': terrain,
        'start': START_POS,
        'end':   END_POS,
    }


def _map_haste_garden() -> dict:
    """Three haste patches on the diagonal + decorative obstacle corners."""
    terrain: dict = {}
    for cr, cc in [(10, 15), (20, 30), (30, 45)]:
        _rect(terrain, cr - 1, cc - 1, cr + 1, cc + 1, TERRAIN_HASTE)
    _rect(terrain, 0, 55, 3, 59, TERRAIN_OBSTACLE)
    _rect(terrain, 36, 0, 39, 4, TERRAIN_OBSTACLE)
    return {
        'name':  'Haste Garden',
        'terrain': terrain,
        'start': START_POS,
        'end':   END_POS,
    }


_MAP_FACTORIES = [_map_open_field, _map_chokepoint_pass, _map_haste_garden]
ALL_MAP_NAMES = [fn()['name'] for fn in _MAP_FACTORIES]


def pick_random_map(exclude_name: str | None = None,
                    allowed_names: set | None = None) -> dict:
    """Pick a map for a new run.
    - allowed_names filters the candidate pool (meta unlocks gate this).
    - exclude_name skips the previous run's map if more than one remains.
    Falls back gracefully if filters would empty the pool.
    """
    pool = list(_MAP_FACTORIES)
    if allowed_names is not None:
        filtered = [fn for fn in pool if fn()['name'] in allowed_names]
        if filtered:
            pool = filtered
    if exclude_name is not None and len(pool) > 1:
        pool = [fn for fn in pool if fn()['name'] != exclude_name]
    return random.choice(pool)()


def get_map_by_name(name: str) -> dict | None:
    for fn in _MAP_FACTORIES:
        m = fn()
        if m['name'] == name:
            return m
    return None


def obstacle_cells(map_data: dict) -> set:
    return {pos for pos, kind in map_data['terrain'].items()
            if kind == TERRAIN_OBSTACLE}


def haste_cells(map_data: dict) -> set:
    return {pos for pos, kind in map_data['terrain'].items()
            if kind == TERRAIN_HASTE}
