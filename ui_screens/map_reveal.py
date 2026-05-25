"""
Map reveal screen — first thing shown each run. Renders the map with terrain
features visible so the player can see the lay of the land before drafting.

State transition: MAP_REVEAL -> (DRAFT once 1.3 lands; PLAYING for now).
"""
import pygame
from constants import (
    WINDOW_WIDTH, WINDOW_HEIGHT,
    SIDEBAR_X, SIDEBAR_WIDTH, GRID_Y, GRID_HEIGHT,
    C_SIDEBAR, C_TOPBAR, C_WHITE, C_GREY,
)
from ui import Button
import maps as _maps


class MapRevealScreen:
    """Reads the live grid and a map_data dict. The playfield (grid) is drawn
    by the caller; this screen renders the top-bar title + sidebar overlay."""

    def __init__(self, map_data: dict):
        self.map_data = map_data
        self.done     = False

        btn_w = SIDEBAR_WIDTH - 30
        btn_h = 50
        btn_x = SIDEBAR_X + 15
        btn_y = GRID_Y + GRID_HEIGHT - 70
        self._btn_continue = Button(
            pygame.Rect(btn_x, btn_y, btn_w, btn_h),
            'Continue', color=(45, 100, 60), hover_color=(60, 140, 80),
            font_size=22,
        )

    # ── event ────────────────────────────────────────────────────────────────
    def handle_event(self, event: pygame.event.Event) -> bool:
        """Returns True when the player advances."""
        if self._btn_continue.handle_event(event):
            self.done = True
            return True
        if event.type == pygame.KEYDOWN and event.key in (
                pygame.K_RETURN, pygame.K_SPACE):
            self.done = True
            return True
        return False

    # ── draw ─────────────────────────────────────────────────────────────────
    def draw(self, surface: pygame.Surface):
        """Caller has already painted the grid in the playfield. We paint the
        top bar title and sidebar info panel on top."""
        self._draw_top_bar(surface)
        self._draw_sidebar(surface)

    def _draw_top_bar(self, surface: pygame.Surface):
        pygame.draw.rect(surface, C_TOPBAR, (0, 0, WINDOW_WIDTH, GRID_Y))
        f = pygame.font.SysFont(None, 36)
        title = f.render(f"Map: {self.map_data['name']}", True, C_WHITE)
        surface.blit(title, title.get_rect(midleft=(20, GRID_Y // 2)))
        f2 = pygame.font.SysFont(None, 20)
        sub = f2.render('— Map Reveal —', True, (160, 180, 210))
        surface.blit(sub, sub.get_rect(midleft=(420, GRID_Y // 2)))

    def _draw_sidebar(self, surface: pygame.Surface):
        pygame.draw.rect(surface, C_SIDEBAR,
                         (SIDEBAR_X, GRID_Y, SIDEBAR_WIDTH, GRID_HEIGHT))
        pygame.draw.line(surface, (40, 55, 80),
                         (SIDEBAR_X, GRID_Y),
                         (SIDEBAR_X, GRID_Y + GRID_HEIGHT), 2)

        x = SIDEBAR_X + 14
        y = GRID_Y + 14

        f_title = pygame.font.SysFont(None, 24)
        f_body  = pygame.font.SysFont(None, 18)
        f_small = pygame.font.SysFont(None, 16)

        t = f_title.render(self.map_data['name'], True, C_WHITE)
        surface.blit(t, (x, y)); y += 32

        # feature counts
        n_obst  = len(_maps.obstacle_cells(self.map_data))
        n_haste = len(_maps.haste_cells(self.map_data))

        y += 8
        t = f_body.render('Terrain Features', True, (200, 215, 235))
        surface.blit(t, (x, y)); y += 22

        # legend swatch + label
        for label, color, count in [
            ('Obstacle (impassable)', _maps.TERRAIN_COLORS[_maps.TERRAIN_OBSTACLE], n_obst),
            ('Haste tile (+speed)',  _maps.TERRAIN_COLORS[_maps.TERRAIN_HASTE],    n_haste),
        ]:
            swatch = pygame.Rect(x, y + 2, 14, 14)
            pygame.draw.rect(surface, color, swatch)
            pygame.draw.rect(surface, (200, 200, 200), swatch, 1)
            t = f_body.render(f'{label}  ×{count}', True, C_WHITE)
            surface.blit(t, (x + 22, y)); y += 22

        # entry/exit hint
        y += 14
        t = f_body.render('Entry: top-left  (green)', True, (180, 220, 200))
        surface.blit(t, (x, y)); y += 20
        t = f_body.render('Exit:  bottom-right (red)', True, (220, 180, 180))
        surface.blit(t, (x, y)); y += 26

        # blurb
        for line in [
            'Scout the terrain.',
            'Obstacles block towers',
            'and enemy paths.',
            'Haste tiles speed up',
            'ground enemies.',
        ]:
            t = f_small.render(line, True, C_GREY)
            surface.blit(t, (x, y)); y += 16

        # continue button
        self._btn_continue.update(pygame.mouse.get_pos())
        self._btn_continue.draw(surface)

        # keyboard hint above button
        f_hint = pygame.font.SysFont(None, 14)
        hint = f_hint.render('[Enter / Space]', True, (140, 160, 180))
        surface.blit(hint, hint.get_rect(
            center=(self._btn_continue.rect.centerx,
                    self._btn_continue.rect.top - 8)))
