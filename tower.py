import math
import pygame
import constants as C   # live-read tunables (UPGRADE_*, SELL_RATIO, ...)
from constants import (
    TILE_SIZE, GRID_X, GRID_Y,
    TOWER_TILES, TOWER_PX,
    TOWER_DATA,
    UPGRADE_COST_MULTS, MAX_LEVEL,
)
from projectile import Projectile, Explosion


class Tower:
    def __init__(self, row: int, col: int, tower_type: str,
                 enemies_ref: list, projectiles_ref: list, explosions_ref: list):
        self.row  = row
        self.col  = col
        self.ttype = tower_type

        self._enemies    = enemies_ref
        self._projs      = projectiles_ref
        self._explosions = explosions_ref

        td = TOWER_DATA[tower_type]
        self.base_cost   = td['cost']
        self.total_spent = td['cost']    # tracks investment for sell value

        self.level     = 1
        self.refresh_stats()

        self._atk_cd = 0.0
        # per-aura mutable state (tick countdowns, etc.) — parallel to self.auras
        self._aura_state: list[dict] = [{} for _ in self.auras]

        self.px, self.py = self._centre_pixel()

    def refresh_stats(self):
        """Recompute live stats from TOWER_DATA + current upgrade multipliers.
        Call after the dashboard tweaks a value so existing towers reflect it.
        Compounds with no projectile use 0 damage/atk_rate, skipped in update()."""
        td = TOWER_DATA[self.ttype]
        n  = self.level - 1
        self.damage      = float(td.get('damage', 0))   * (C.UPGRADE_DMG_MULT   ** n)
        self.range_t     = float(td.get('range', 0))    * (C.UPGRADE_RANGE_MULT ** n)
        self.range_px    = self.range_t * TILE_SIZE
        self.atk_rate    = float(td.get('atk_rate', 0)) * (C.UPGRADE_RATE_MULT  ** n)
        self.proj_speed  = float(td.get('proj_speed', 0))
        self.damage_type = td.get('damage_type', 'Kinetic')
        self.base_cost   = td['cost']
        self.auras       = td.get('auras', [])

    def _centre_pixel(self):
        x = GRID_X + self.col * TILE_SIZE + TOWER_PX // 2
        y = GRID_Y + self.row * TILE_SIZE + TOWER_PX // 2
        return x, y

    # ── upgrade / sell ────────────────────────────────────────────────────────

    def upgrade_cost(self) -> int | None:
        target = self.level + 1
        if target > MAX_LEVEL:
            return None
        if not TOWER_DATA[self.ttype].get('upgradeable', True):
            return None
        return int(self.base_cost * UPGRADE_COST_MULTS[target])

    def upgrade(self):
        if self.level >= MAX_LEVEL:
            return
        cost = self.upgrade_cost()
        self.total_spent += cost
        self.level       += 1
        self.refresh_stats()

    def sell_value(self) -> int:
        return int(self.total_spent * C.SELL_RATIO)

    # ── update (attack + auras) ───────────────────────────────────────────────

    def update(self, dt: float, speed_mult: float = 1.0) -> int:
        """Returns gold earned from aura kills this frame (projectile kills
        flow through Projectile.update). Returns 0 when nothing was killed."""
        if self.atk_rate > 0 and self.damage > 0:
            self._fire_projectile(dt, speed_mult)
        return self._tick_auras(dt, speed_mult)

    def _fire_projectile(self, dt: float, speed_mult: float):
        self._atk_cd -= dt * speed_mult
        if self._atk_cd > 0:
            return
        target = self._pick_target()
        if target is None:
            return
        self._atk_cd = 1.0 / self.atk_rate
        self._projs.append(Projectile(
            float(self.px), float(self.py),
            target, self.ttype,
            self.damage, self.proj_speed,
            self._enemies, self._explosions,
        ))

    def _pick_target(self):
        """Return furthest-along enemy in range, or None."""
        best, best_prog = None, -1e9
        for e in self._enemies:
            if not e.alive:
                continue
            dist = math.hypot(e.x - self.px, e.y - self.py)
            if dist <= self.range_px:
                p = e.progress()
                if p > best_prog:
                    best, best_prog = e, p
        return best

    # ── auras ─────────────────────────────────────────────────────────────────
    # New aura kind = add an `_aura_<kind>` method below. Params live in
    # COMPOUND_DATA[name]['auras'][i]; per-instance state lives in
    # self._aura_state[i]. No branches in update — dispatch is by name.

    def _tick_auras(self, dt: float, speed_mult: float) -> int:
        gold = 0
        for aura, state in zip(self.auras, self._aura_state):
            handler = getattr(self, '_aura_' + aura['kind'])
            gold += handler(aura, state, dt, speed_mult)
        return gold

    def _aura_slow(self, aura, state, dt, speed_mult) -> int:
        radius_px = aura['radius'] * TILE_SIZE
        factor    = aura['speed_mult']
        duration  = aura['duration']
        for e in self._enemies:
            if not e.alive:
                continue
            if math.hypot(e.x - self.px, e.y - self.py) <= radius_px:
                e.apply_slow(factor, duration)
        return 0

    _TICK_EPS = 1e-7  # FP slack so a tick lands when cd hits exactly 0

    def _aura_damage(self, aura, state, dt, speed_mult) -> int:
        interval = aura['tick_interval']
        state['cd'] = state.get('cd', interval) - dt * speed_mult
        if state['cd'] > self._TICK_EPS:
            return 0
        # carry leftover so we don't drift under fractional dt or stack ticks
        # on large dt (paused frames, slow machine)
        state['cd'] += interval

        radius_px   = aura['radius'] * TILE_SIZE
        damage      = aura['damage_per_tick']
        dtype       = aura['damage_type']
        armor_bonus = aura.get('armor_bonus', {})
        ground_only = aura.get('ground_only', False)

        gold = 0
        for e in self._enemies:
            if not e.alive:
                continue
            if ground_only and not e.is_ground_target():
                continue
            if math.hypot(e.x - self.px, e.y - self.py) > radius_px:
                continue
            was_alive = e.alive
            e.take_damage(damage * armor_bonus.get(e.armor, 1.0), dtype)
            if was_alive and not e.alive:
                gold += e.reward
        return gold

    def _aura_ground_flyer(self, aura, state, dt, speed_mult) -> int:
        """Smoke's anti-flying: while a flyer is in the aura, accumulate
        grounding at duration_per_tile seconds per tile traversed. The flyer
        is then forced through the maze path until the grounding ticks off."""
        radius_px = aura['radius'] * TILE_SIZE
        per_tile  = aura['duration_per_tile']
        for e in self._enemies:
            if not e.alive or not e.flying:
                continue
            if math.hypot(e.x - self.px, e.y - self.py) > radius_px:
                continue
            if e.speed <= 0:
                continue
            tiles_per_sec = e.speed / TILE_SIZE
            e.apply_grounding(dt * speed_mult * tiles_per_sec * per_tile)
        return 0

    # ── draw ─────────────────────────────────────────────────────────────────

    def draw(self, surface: pygame.Surface, selected: bool = False,
             show_range: bool = False):
        td = TOWER_DATA[self.ttype]
        bc = td['body_col']
        ac = td['acc_col']
        px, py = self.px, self.py
        ts = TOWER_PX   # drawing scale: matches the old 32px tile size

        # aura rings — always visible so the player sees the effect zone
        for aura in self.auras:
            self._draw_aura_ring(surface, px, py, aura, bc)

        # range ring when selected / hovered (projectile range, not aura)
        if (show_range or selected) and self.range_px > 0:
            ring_surf = pygame.Surface(
                (int(self.range_px * 2 + 4), int(self.range_px * 2 + 4)),
                pygame.SRCALPHA
            )
            cx = cy = int(self.range_px) + 2
            pygame.draw.circle(ring_surf, (255, 255, 255, 35),
                               (cx, cy), int(self.range_px))
            pygame.draw.circle(ring_surf, (255, 255, 255, 90),
                               (cx, cy), int(self.range_px), 1)
            surface.blit(ring_surf,
                         (px - int(self.range_px) - 2,
                          py - int(self.range_px) - 2))

        self._draw_glyph(surface, px, py, td.get('symbol', td['name']), bc, ac, ts)

        anchor_x = GRID_X + self.col * TILE_SIZE
        anchor_y = GRID_Y + self.row * TILE_SIZE

        # upgrade indicator dots — only shown for upgraded towers (level 2+),
        # so unupgraded level-1 towers stay visually clean
        for i in range(self.level - 1):
            dot_x = anchor_x + TOWER_PX - 5 - i * 7
            dot_y = anchor_y + 4
            pygame.draw.circle(surface, (255, 230, 0), (dot_x, dot_y), 3)

        if selected:
            r = pygame.Rect(anchor_x, anchor_y, TOWER_PX, TOWER_PX)
            pygame.draw.rect(surface, (255, 255, 100), r, 2)

    # Aura ring tint per kind. None → fall back to body_col.
    _AURA_RING_COL = {
        'slow':         (90, 180, 240),
        'damage':       None,
        'ground_flyer': (200, 200, 210),
    }

    def _draw_aura_ring(self, surface, px, py, aura, body_col):
        r_px = int(aura['radius'] * TILE_SIZE)
        if r_px <= 0:
            return
        tint = Tower._AURA_RING_COL.get(aura['kind']) or body_col
        size = r_px * 2 + 4
        s = pygame.Surface((size, size), pygame.SRCALPHA)
        pygame.draw.circle(s, (*tint, 28), (r_px + 2, r_px + 2), r_px)
        pygame.draw.circle(s, (*tint, 110), (r_px + 2, r_px + 2), r_px, 1)
        surface.blit(s, (px - r_px - 2, py - r_px - 2))

    _glyph_font = None  # lazy-init at first draw (pygame needs to be inited)

    def _draw_glyph(self, s, px, py, symbol, bc, ac, ts):
        """Render the standard element glyph: rounded body + accent border +
        centered symbol. Compounds may override later with bespoke visuals."""
        half = ts // 2 - 2
        body = pygame.Rect(px - half, py - half, half * 2, half * 2)
        pygame.draw.rect(s, bc, body, border_radius=3)
        pygame.draw.rect(s, ac, body, 2, border_radius=3)

        if Tower._glyph_font is None:
            Tower._glyph_font = pygame.font.SysFont(None, 20, bold=True)
        # contrast: dark symbol on light bodies, light on dark
        lum = 0.299 * bc[0] + 0.587 * bc[1] + 0.114 * bc[2]
        text_col = (15, 15, 15) if lum > 140 else (245, 245, 245)
        t = Tower._glyph_font.render(symbol, True, text_col)
        s.blit(t, t.get_rect(center=(px, py)))
