import pygame
from constants import (
    TILE_SIZE, GRID_COLS, GRID_ROWS, GRID_X, GRID_Y,
    GRID_WIDTH, GRID_HEIGHT,
    TOWER_TILES, TOWER_PX,
    START_POS, END_POS,
    C_GRASS, C_GRASS2, C_PATH, C_PATH2, C_START_BG, C_END_BG,
    C_TOWER_BASE, C_TOWER_BASE2,
    C_GRID_LINE, C_WHITE, C_DANGER, C_SUCCESS,
    TERRAIN_COMPOUND_DATA,
)
from pathfinder import astar
import maps as _maps


def tower_cells(row: int, col: int) -> list:
    """Return the (row, col) cells a tower anchored at (row, col) occupies."""
    return [(row + dr, col + dc)
            for dr in range(TOWER_TILES)
            for dc in range(TOWER_TILES)]


def _shade(rgb: tuple, factor: float) -> tuple:
    return (int(rgb[0] * factor), int(rgb[1] * factor), int(rgb[2] * factor))


class Grid:
    def __init__(self, map_data: dict | None = None):
        # Per-run terrain. obstacles are impassable + unbuildable; haste tiles
        # are passable, buildable (towers can occupy), and buff enemies on them.
        if map_data is None:
            map_data = _maps.get_map_by_name('Open Field') or _maps.pick_random_map()
        self.map_data    = map_data
        self.obstacles   = _maps.obstacle_cells(map_data)
        self.haste_cells = _maps.haste_cells(map_data)

        self.blocked: set  = set()   # (row, col) cells occupied by towers
        # Terrain compounds: cells where a chemistry interaction left permanent
        # geometry behind. Value = compound name (key into TERRAIN_COMPOUND_DATA).
        self.terrain_compounds: dict[tuple, str] = {}
        self.path:    list = []      # current A* path as [(row,col), ...]
        self._refresh_path()

    # ── coordinate helpers ────────────────────────────────────────────────────

    def grid_to_pixel(self, row: int, col: int) -> tuple[int, int]:
        """Centre pixel of grid cell."""
        x = GRID_X + col * TILE_SIZE + TILE_SIZE // 2
        y = GRID_Y + row * TILE_SIZE + TILE_SIZE // 2
        return x, y

    def pixel_to_grid(self, px: int, py: int) -> tuple[int, int] | None:
        """Return (row, col) for a pixel, or None if outside grid."""
        col = (px - GRID_X) // TILE_SIZE
        row = (py - GRID_Y) // TILE_SIZE
        if 0 <= row < GRID_ROWS and 0 <= col < GRID_COLS:
            return row, col
        return None

    # ── placement ─────────────────────────────────────────────────────────────

    def can_place(self, row: int, col: int) -> bool:
        """True if a TOWER_TILES × TOWER_TILES tower can be anchored at (row, col)."""
        cells = tower_cells(row, col)
        for (r, c) in cells:
            if not (0 <= r < GRID_ROWS and 0 <= c < GRID_COLS):
                return False
            if (r, c) in self.blocked:
                return False
            if (r, c) in self.obstacles:
                return False
            if (r, c) in self.terrain_compounds:
                return False
            if (r, c) == START_POS or (r, c) == END_POS:
                return False
        test = self.blocked | self.obstacles | self._terrain_blocking_cells() | set(cells)
        return astar(test) is not None

    def place(self, row: int, col: int) -> bool:
        if not self.can_place(row, col):
            return False
        self.blocked.update(tower_cells(row, col))
        self._refresh_path()
        return True

    def remove(self, row: int, col: int):
        for cell in tower_cells(row, col):
            self.blocked.discard(cell)
        self._refresh_path()

    def path_blocked(self) -> set:
        """Cells the pathfinder must avoid (towers + map obstacles + terrain
        compounds). Tower auras (Smoke, Water, Rust) are damage zones, not
        terrain — they MUST NOT appear here on either layer (ground or
        grounded-flyer). Adding aura cells would re-introduce the 2.5.0 bug."""
        return self.blocked | self.obstacles | self._terrain_blocking_cells()

    def _terrain_blocking_cells(self) -> set:
        return {cell for cell, name in self.terrain_compounds.items()
                if TERRAIN_COMPOUND_DATA[name].get('blocks_pathing', False)}

    def add_terrain_compound(self, cells: list, name: str):
        for cell in cells:
            self.terrain_compounds[cell] = name
        self._refresh_path()

    def _refresh_path(self):
        p = astar(self.path_blocked())
        if p:
            self.path = p

    # ── drawing ───────────────────────────────────────────────────────────────

    def draw(self, surface: pygame.Surface,
             hovered: tuple | None = None,
             placing_valid: bool = True):

        for row in range(GRID_ROWS):
            for col in range(GRID_COLS):
                rx = GRID_X + col * TILE_SIZE
                ry = GRID_Y + row * TILE_SIZE
                rect = pygame.Rect(rx, ry, TILE_SIZE, TILE_SIZE)

                pos = (row, col)

                if pos == START_POS:
                    color = C_START_BG
                elif pos == END_POS:
                    color = C_END_BG
                elif pos in self.blocked:
                    color = C_TOWER_BASE if (row + col) % 2 == 0 else C_TOWER_BASE2
                elif pos in self.terrain_compounds:
                    spec = TERRAIN_COMPOUND_DATA[self.terrain_compounds[pos]]
                    base = spec['color']
                    color = base if (row + col) % 2 == 0 else _shade(base, 0.88)
                elif pos in self.obstacles:
                    base = _maps.TERRAIN_COLORS[_maps.TERRAIN_OBSTACLE]
                    color = base if (row + col) % 2 == 0 else _shade(base, 0.85)
                elif pos in self.haste_cells:
                    base = _maps.TERRAIN_COLORS[_maps.TERRAIN_HASTE]
                    color = base if (row + col) % 2 == 0 else _shade(base, 0.85)
                else:
                    color = C_GRASS if (row + col) % 2 == 0 else C_GRASS2

                pygame.draw.rect(surface, color, rect)

                # terrain compound border + symbol so player reads it as a wall
                if pos in self.terrain_compounds:
                    spec = TERRAIN_COMPOUND_DATA[self.terrain_compounds[pos]]
                    pygame.draw.rect(surface, spec['border'], rect, 1)

                # grid lines
                pygame.draw.rect(surface, C_GRID_LINE, rect, 1)

        # start / end labels
        sr, sc = START_POS
        er, ec = END_POS
        font = pygame.font.SysFont(None, 14)
        for (r, c), label in [((sr, sc), 'S'), ((er, ec), 'E')]:
            px = GRID_X + c * TILE_SIZE + TILE_SIZE // 2
            py = GRID_Y + r * TILE_SIZE + TILE_SIZE // 2
            txt = font.render(label, True, C_WHITE)
            surface.blit(txt, txt.get_rect(center=(px, py)))

        # hover highlight (TOWER_PX × TOWER_PX so player sees the full footprint)
        if hovered:
            hr, hc = hovered
            hx = GRID_X + hc * TILE_SIZE
            hy = GRID_Y + hr * TILE_SIZE
            overlay = pygame.Surface((TOWER_PX, TOWER_PX), pygame.SRCALPHA)
            color = (80, 200, 80, 100) if placing_valid else (200, 60, 60, 110)
            overlay.fill(color)
            surface.blit(overlay, (hx, hy))
