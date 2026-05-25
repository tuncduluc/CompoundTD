import math
import pygame
from constants import TILE_SIZE, TOWER_DATA


class Projectile:
    def __init__(self, x: float, y: float, target, tower_type: str,
                 damage: float, speed: float, all_enemies: list,
                 explosions: list | None = None):
        self.x = x
        self.y = y
        self.target      = target
        self.ttype       = tower_type
        self.damage      = damage
        self.speed       = speed
        self.all_enemies = all_enemies
        self._explosions = explosions if explosions is not None else []
        self.alive       = True

        td = TOWER_DATA[tower_type]
        self.color        = td['proj_col']
        self.damage_type  = td['damage_type']
        self.ignore_armor = td.get('ignore_armor')

        # Pierce projectiles fly in a fixed direction past the first target,
        # hitting every enemy in line with geometric damage falloff. Cap at
        # the source tower's range to keep them from streaking off-screen.
        self.pierce = td.get('pierce', False)
        if self.pierce:
            dx, dy = target.x - x, target.y - y
            d = math.hypot(dx, dy) or 1.0
            self.vx = dx / d * speed
            self.vy = dy / d * speed
            self._traveled    = 0.0
            self._max_dist    = td.get('range', 0) * TILE_SIZE
            self._hit_ids     = set()
            self._hit_count   = 0
            self._falloff     = td.get('pierce_falloff', 1.0)

    def update(self, dt: float) -> int:
        if not self.alive:
            return 0
        if self.pierce:
            return self._update_pierce(dt)

        if not self.target or not self.target.alive:
            self.alive = False
            return 0

        dx, dy = self.target.x - self.x, self.target.y - self.y
        dist   = math.hypot(dx, dy)
        travel = self.speed * dt

        if dist <= travel + 4:
            self.alive = False
            return self._hit_enemy(self.target)

        ratio = travel / dist
        self.x += dx * ratio
        self.y += dy * ratio
        return 0

    def _update_pierce(self, dt: float) -> int:
        step = self.speed * dt
        self.x += self.vx * dt
        self.y += self.vy * dt
        self._traveled += step
        if self._traveled > self._max_dist:
            self.alive = False
            return 0

        gold = 0
        for e in self.all_enemies:
            if not e.alive or id(e) in self._hit_ids:
                continue
            if math.hypot(e.x - self.x, e.y - self.y) > e.radius + 4:
                continue
            dmg = self.damage * (self._falloff ** self._hit_count)
            was_alive = e.alive
            e.take_damage(dmg, self.damage_type, self.ignore_armor)
            self._hit_ids.add(id(e))
            self._hit_count += 1
            if was_alive and not e.alive:
                gold += e.reward
        return gold

    def _hit_enemy(self, enemy) -> int:
        if not enemy or not enemy.alive:
            return 0
        enemy.take_damage(self.damage, self.damage_type, self.ignore_armor)
        return enemy.reward if not enemy.alive else 0

    def draw(self, surface: pygame.Surface):
        if not self.alive:
            return
        ix, iy = int(self.x), int(self.y)
        pygame.draw.circle(surface, self.color, (ix, iy), 4)


class Explosion:
    """Short-lived visual effect — used by future AoE compounds (Methane,
    NaOH bomb). Kept here so tower auras can spawn FX without a new module."""
    def __init__(self, x: float, y: float, radius: float):
        self.x     = x
        self.y     = y
        self.max_r = radius
        self.timer = 0.25
        self.max_t = 0.25
        self.alive = True

    def update(self, dt: float):
        self.timer -= dt
        if self.timer <= 0:
            self.alive = False

    def draw(self, surface: pygame.Surface):
        if not self.alive:
            return
        pct = 1.0 - self.timer / self.max_t
        r   = int(self.max_r * pct)
        if r < 1:
            return
        alpha = int(200 * (1 - pct))
        s = pygame.Surface((r * 2 + 2, r * 2 + 2), pygame.SRCALPHA)
        col = (255, int(150 * (1 - pct)), 0, alpha)
        pygame.draw.circle(s, col, (r + 1, r + 1), r)
        surface.blit(s, (int(self.x) - r - 1, int(self.y) - r - 1))
