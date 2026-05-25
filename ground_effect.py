"""
Ground-effect tiles — patches/zones placed on the grid by towers like Methane.

Generic system: a GroundEffect sits on a single cell with a `kind` looked up in
GROUND_EFFECTS_DATA. When a ground enemy enters its cell, it detonates with
an AoE around the patch center, then enters cooldown. Adding a new ground-
effect kind = one entry in GROUND_EFFECTS_DATA + one tower data ref. No code
changes here unless the new kind needs novel behavior on top of detonate.
"""
import math
from constants import (
    GROUND_EFFECTS_DATA, TILE_SIZE, GRID_X, GRID_Y,
)


class GroundEffect:
    def __init__(self, kind: str, cell: tuple, source):
        self.kind     = kind
        self.cell     = cell
        self.source   = source     # owning Tower; patches die with their tower
        self.spec     = GROUND_EFFECTS_DATA[kind]
        self.cooldown = 0.0        # seconds until active again; 0 = active

        cx = GRID_X + cell[1] * TILE_SIZE + TILE_SIZE / 2
        cy = GRID_Y + cell[0] * TILE_SIZE + TILE_SIZE / 2
        self.px, self.py = cx, cy
        self.alive = True

    @property
    def active(self) -> bool:
        return self.cooldown <= 0.0

    def tick(self, dt: float, speed_mult: float):
        if self.cooldown > 0:
            self.cooldown = max(0.0, self.cooldown - dt * speed_mult)

    def try_detonate(self, enemies: list) -> int:
        """If any ground enemy is on this patch's tile, detonate and apply AoE.
        Returns gold from kills. Patch enters cooldown after detonation."""
        if not self.active:
            return 0
        triggered = False
        for e in enemies:
            if not e.alive or not e.is_ground_target():
                continue
            if e.grid_pos() != self.cell:
                continue
            triggered = True
            break
        if not triggered:
            return 0

        spec       = self.spec
        radius_px  = spec['radius'] * TILE_SIZE
        damage     = spec['damage']
        dtype      = spec['damage_type']
        gold = 0
        for e in enemies:
            if not e.alive or not e.is_ground_target():
                continue
            if math.hypot(e.x - self.px, e.y - self.py) > radius_px:
                continue
            was_alive = e.alive
            e.take_damage(damage, dtype)
            if was_alive and not e.alive:
                gold += e.reward

        self.cooldown = spec['cooldown']
        return gold

    def draw(self, surface):
        import pygame
        rx = GRID_X + self.cell[1] * TILE_SIZE
        ry = GRID_Y + self.cell[0] * TILE_SIZE
        rect = (rx + 2, ry + 2, TILE_SIZE - 4, TILE_SIZE - 4)
        if self.active:
            tint = (170, 220, 140, 130)
        else:
            # Cooldown fades from dark to translucent as it nears regeneration.
            cd_max = self.spec['cooldown']
            ratio = self.cooldown / cd_max if cd_max else 0
            alpha = int(40 + 60 * (1.0 - ratio))
            tint = (110, 150, 90, alpha)
        s = pygame.Surface((rect[2], rect[3]), pygame.SRCALPHA)
        s.fill(tint)
        surface.blit(s, (rect[0], rect[1]))


def place_tower_patches(tower, grid, ground_effects: list):
    """Create the patches a tower's data declares around its 2×2 footprint.
    Skips cells off-grid or already blocked (tower, obstacle, terrain compound)."""
    from constants import TOWER_DATA, GRID_ROWS, GRID_COLS, START_POS, END_POS
    td = TOWER_DATA[tower.ttype]
    patches_spec = td.get('patches')
    if not patches_spec:
        return
    kind    = patches_spec['kind']
    blocked = grid.path_blocked()
    for dr, dc in patches_spec['offsets']:
        cell = (tower.row + dr, tower.col + dc)
        if not (0 <= cell[0] < GRID_ROWS and 0 <= cell[1] < GRID_COLS):
            continue
        if cell in blocked or cell == START_POS or cell == END_POS:
            continue
        ground_effects.append(GroundEffect(kind, cell, tower))


def remove_tower_patches(tower, ground_effects: list):
    """Drop every patch owned by a tower (called when it's sold/destroyed)."""
    for ge in ground_effects:
        if ge.source is tower:
            ge.alive = False
