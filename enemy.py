import math
import pygame
import constants as C   # live-read DAMAGE_TYPE_MULT
from constants import (
    TILE_SIZE, GRID_X, GRID_Y,
    START_POS, END_POS, GRID_ROWS, GRID_COLS,
    ENEMY_DATA, C_WHITE,
)
from pathfinder import astar
from maps import HASTE_SPEED_MULT


class Enemy:
    _id_counter = 0

    def __init__(self, enemy_type: str, path: list, hp_mult: float = 1.0):
        Enemy._id_counter += 1
        self.eid  = Enemy._id_counter
        self.etype = enemy_type
        d = ENEMY_DATA[enemy_type]

        self.max_hp    = d['hp'] * hp_mult
        self.hp        = float(self.max_hp)
        self.base_speed = d['speed']
        self.speed      = float(self.base_speed)
        self.reward     = d['reward']
        self.color      = d['color']
        self.radius     = d['radius']
        self.lives_dmg  = d['lives_dmg']
        self.flying     = d['flying']
        self.armor      = d['armor']

        self.alive       = True
        self.reached_end = False

        self.slow_timer  = 0.0
        self.slow_factor = 1.0   # 1 = normal, 0.45 = slowed
        self.on_haste    = False  # true while standing on a haste terrain tile

        # Smoke's anti-flying: while > 0, flyers move along the maze path
        # instead of straight-flight. Accumulated by tower aura per dt.
        self.grounded_remaining = 0.0

        # pixel position starts at centre of start tile
        sr, sc = START_POS
        self.x = float(GRID_X + sc * TILE_SIZE + TILE_SIZE // 2)
        self.y = float(GRID_Y + sr * TILE_SIZE + TILE_SIZE // 2)

        if self.flying:
            er, ec = END_POS
            self.dest_x = float(GRID_X + ec * TILE_SIZE + TILE_SIZE // 2)
            self.dest_y = float(GRID_Y + er * TILE_SIZE + TILE_SIZE // 2)
            self.path   = []
            self.wp_idx = 0
        else:
            self.path   = list(path)   # own copy
            self.wp_idx = 1            # start at index 1 (0 is spawn cell)

    # ── helpers ───────────────────────────────────────────────────────────────

    def grid_pos(self) -> tuple[int, int]:
        """Current grid cell (row, col)."""
        col = int((self.x - GRID_X) // TILE_SIZE)
        row = int((self.y - GRID_Y) // TILE_SIZE)
        row = max(0, min(GRID_ROWS - 1, row))
        col = max(0, min(GRID_COLS - 1, col))
        return row, col

    def apply_slow(self, factor: float, duration: float):
        if factor < self.slow_factor or self.slow_timer <= 0:
            self.slow_factor = factor
            self.slow_timer  = duration

    def apply_grounding(self, seconds: float):
        # Cap so a flyer parked permanently in Smoke doesn't accumulate years
        # of grounding it has to walk off later.
        self.grounded_remaining = min(self.grounded_remaining + seconds, 30.0)

    def is_ground_target(self) -> bool:
        """True when a ground-only effect (Smoke DoT, Methane patch) should
        target this enemy. Includes grounded flyers."""
        return not self.flying or self.grounded_remaining > 0

    def reroute(self, blocked: set):
        """Recompute shortest path from current cell to exit after maze changes.

        Ground enemies always reroute. Flyers only reroute while grounded —
        their straight-flight path doesn't touch the maze geometry, so a
        rebuild there would be wasted work. `blocked` must reflect tower /
        terrain footprints only; aura cells (Smoke, Water, Rust) are damage
        zones, not terrain, and never belong in this set."""
        if not self.alive:
            return
        if self.flying and self.grounded_remaining <= 0:
            return
        cur = self.grid_pos()
        new_path = astar(blocked, start=cur)
        if not new_path:
            return   # very rare; keep old path as fallback
        self.path   = new_path
        self.wp_idx = 1
        if self.wp_idx >= len(self.path):
            # already on the exit cell
            self.reached_end = True
            self.alive = False

    # ── update ────────────────────────────────────────────────────────────────

    def update(self, dt: float, haste_cells: set | None = None,
               blocked_cells: set | None = None):
        if not self.alive:
            return

        # slow tick
        if self.slow_timer > 0:
            self.slow_timer -= dt
            if self.slow_timer <= 0:
                self.slow_timer  = 0
                self.slow_factor = 1.0
        self.speed = self.base_speed * self.slow_factor

        # grounding tick (only matters for flyers, but cheap to always run).
        # When grounding wears off, drop the maze path so the next grounding
        # event lazy-computes a fresh A* from the flyer's current cell — a
        # stale path from a previous grounding can point at obsolete
        # waypoints and make the flyer crawl backwards near smoke.
        if self.grounded_remaining > 0:
            self.grounded_remaining = max(0.0, self.grounded_remaining - dt)
            if self.grounded_remaining == 0.0 and self.flying:
                self.path   = []
                self.wp_idx = 1

        use_path = (not self.flying) or self.grounded_remaining > 0

        # terrain haste applies while using the ground path. Flyers in
        # straight-flight don't touch the ground, so they're unbuffed.
        self.on_haste = False
        if haste_cells and use_path:
            if self.grid_pos() in haste_cells:
                self.speed *= HASTE_SPEED_MULT
                self.on_haste = True

        # Grounded flyers don't have a maze path yet — compute one lazily.
        if use_path and self.flying and not self.path:
            cur = self.grid_pos()
            new_path = astar(blocked_cells or set(), start=cur)
            if new_path:
                self.path = new_path
                self.wp_idx = 1

        move_dist = self.speed * dt

        if use_path and self.path:
            while move_dist > 0 and self.wp_idx < len(self.path):
                wr, wc = self.path[self.wp_idx]
                tx = GRID_X + wc * TILE_SIZE + TILE_SIZE // 2
                ty = GRID_Y + wr * TILE_SIZE + TILE_SIZE // 2
                dist = math.hypot(tx - self.x, ty - self.y)
                if dist <= move_dist:
                    self.x = float(tx)
                    self.y = float(ty)
                    move_dist -= dist
                    self.wp_idx += 1
                    if self.wp_idx >= len(self.path):
                        self.reached_end = True
                        self.alive = False
                        return
                else:
                    ratio = move_dist / dist
                    self.x += (tx - self.x) * ratio
                    self.y += (ty - self.y) * ratio
                    move_dist = 0
        elif self.flying:
            self._move_toward(self.dest_x, self.dest_y, move_dist)
            if math.hypot(self.x - self.dest_x, self.y - self.dest_y) < 4:
                self.reached_end = True
                self.alive = False

    def _move_toward(self, tx: float, ty: float, dist: float):
        dx, dy = tx - self.x, ty - self.y
        d = math.hypot(dx, dy)
        if d == 0:
            return
        ratio = min(dist / d, 1.0)
        self.x += dx * ratio
        self.y += dy * ratio

    def take_damage(self, amount: float, damage_type: str,
                    ignore_armor: list | None = None):
        if ignore_armor and self.armor in ignore_armor:
            mult = 1.0
        else:
            mult = C.DAMAGE_TYPE_MULT[damage_type][self.armor]
        self.hp -= amount * mult
        if self.hp <= 0:
            self.alive = False

    # ── progress: higher = closer to exit (for tower target priority) ────────

    def progress(self) -> float:
        er, ec = END_POS
        ex = GRID_X + ec * TILE_SIZE + TILE_SIZE // 2
        ey = GRID_Y + er * TILE_SIZE + TILE_SIZE // 2
        return -math.hypot(ex - self.x, ey - self.y)

    # ── draw ─────────────────────────────────────────────────────────────────

    def draw(self, surface: pygame.Surface, speed_mult: float = 1.0):
        if not self.alive:
            return

        ix, iy = int(self.x), int(self.y)

        # shadow
        pygame.draw.ellipse(surface, (0, 0, 0, 80),
                            (ix - self.radius, iy + self.radius - 3,
                             self.radius * 2, 6))

        # body
        col = self.color
        if self.slow_timer > 0:
            # tint blue when slowed
            col = (
                max(0, col[0] - 60),
                max(0, col[1] - 30),
                min(255, col[2] + 80),
            )
        pygame.draw.circle(surface, col, (ix, iy), self.radius)
        pygame.draw.circle(surface, (0, 0, 0), (ix, iy), self.radius, 1)

        # flying wings
        if self.flying:
            wc = (200, 220, 255)
            pts_l = [(ix - self.radius, iy),
                     (ix - self.radius - 8, iy - 6),
                     (ix - self.radius - 4, iy + 4)]
            pts_r = [(ix + self.radius, iy),
                     (ix + self.radius + 8, iy - 6),
                     (ix + self.radius + 4, iy + 4)]
            pygame.draw.polygon(surface, wc, pts_l)
            pygame.draw.polygon(surface, wc, pts_r)

        # HP bar
        bar_w = self.radius * 2 + 4
        bar_h = 4
        bx    = ix - bar_w // 2
        by    = iy - self.radius - 7
        pct   = max(0.0, self.hp / self.max_hp)
        pygame.draw.rect(surface, (80, 0, 0), (bx, by, bar_w, bar_h))
        if pct > 0:
            hp_col = (
                int(255 * (1 - pct)),
                int(255 * pct),
                0,
            )
            pygame.draw.rect(surface, hp_col, (bx, by, int(bar_w * pct), bar_h))
