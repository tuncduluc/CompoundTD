"""
Run-end screen — outcome + run stats + 'New Run' button.

Replaces the old GameOverScreen. Reads from RunState for the per-run summary.
1.7 adds an unlock notification panel below the stats when meta unlocks fire.
"""
import pygame
from constants import (
    WINDOW_WIDTH, WINDOW_HEIGHT,
    TOWER_DATA,
    C_WHITE, C_GREY, C_SUCCESS, C_DANGER, C_GOLD_COL,
)
from ui import Button


class RunEndScreen:
    def __init__(self, win: bool, run_state, new_unlocks: list[str] | None = None):
        self.win = win
        self.rs  = run_state
        self.new_unlocks = list(new_unlocks or [])
        self.done = False

        bw, bh = 240, 54
        self._btn_new = Button(
            pygame.Rect((WINDOW_WIDTH - bw) // 2,
                        WINDOW_HEIGHT - 110, bw, bh),
            'New Run',
            color=(45, 100, 60), hover_color=(60, 140, 80), font_size=24,
        )

    def handle_event(self, event) -> bool:
        if self._btn_new.handle_event(event):
            self.done = True
            return True
        if event.type == pygame.KEYDOWN and event.key in (
                pygame.K_RETURN, pygame.K_SPACE):
            self.done = True
            return True
        return False

    def draw(self, surface: pygame.Surface):
        overlay = pygame.Surface((WINDOW_WIDTH, WINDOW_HEIGHT), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, 200))
        surface.blit(overlay, (0, 0))

        cx = WINDOW_WIDTH // 2
        y  = 70

        # outcome banner
        msg     = 'VICTORY' if self.win else 'GAME OVER'
        msg_col = C_SUCCESS if self.win else C_DANGER
        sub     = 'All waves survived.' if self.win else 'The enemy broke through.'
        f_big = pygame.font.SysFont(None, 80)
        t = f_big.render(msg, True, msg_col)
        surface.blit(t, t.get_rect(center=(cx, y))); y += 50

        f_sub = pygame.font.SysFont(None, 28)
        t = f_sub.render(sub, True, C_WHITE)
        surface.blit(t, t.get_rect(center=(cx, y))); y += 50

        # stats panel
        panel_w = 540
        panel_h = 320
        panel_x = cx - panel_w // 2
        panel_y = y
        pygame.draw.rect(surface, (25, 38, 60),
                         (panel_x, panel_y, panel_w, panel_h),
                         border_radius=8)
        pygame.draw.rect(surface, (90, 130, 175),
                         (panel_x, panel_y, panel_w, panel_h),
                         2, border_radius=8)

        py = panel_y + 18
        f_h  = pygame.font.SysFont(None, 26)
        f_b  = pygame.font.SysFont(None, 22)
        f_l  = pygame.font.SysFont(None, 20)

        # map + duration
        t = f_h.render(f"Map: {self.rs.map_name}", True, C_WHITE)
        surface.blit(t, (panel_x + 24, py)); py += 32

        mins, secs = divmod(int(self.rs.elapsed_seconds()), 60)
        t = f_b.render(f"Time: {mins:02d}:{secs:02d}", True, (200, 215, 235))
        surface.blit(t, (panel_x + 24, py)); py += 28

        # two-column stat block
        col_x = panel_x + 24
        col2_x = panel_x + panel_w // 2 + 10
        rows = [
            ('Waves cleared', f'{self.rs.waves_cleared}'),
            ('Gold earned',   f"{self.rs.gold_earned}"),
            ('Towers built',  f'{self.rs.towers_built}'),
            ('Gold left',     f'{self.rs.gold}'),
            ('Lives left',    f'{self.rs.lives}'),
            ('Roster size',   f'{len(self.rs.drafted_roster)}'),
        ]
        for i, (k, v) in enumerate(rows):
            x = col_x if i % 2 == 0 else col2_x
            if i % 2 == 0 and i > 0:
                py += 28
            kt = f_b.render(f"{k}:", True, C_GREY)
            vt = f_b.render(v, True, C_WHITE)
            surface.blit(kt, (x, py))
            surface.blit(vt, (x + 160, py))
        py += 38

        # roster line
        if self.rs.drafted_roster:
            names = ', '.join(TOWER_DATA[t]['name'] for t in self.rs.drafted_roster)
            t = f_l.render(f"Drafted: {names}", True, (200, 220, 200))
            t = self._clip(t, panel_w - 48)
            surface.blit(t, (panel_x + 24, py))

        # Unlock notification panel — only shown when something new was unlocked.
        if self.new_unlocks:
            ux = cx - panel_w // 2
            uy = panel_y + panel_h + 16
            uh = 28 + 22 * len(self.new_unlocks)
            pygame.draw.rect(surface, (40, 70, 50),
                             (ux, uy, panel_w, uh), border_radius=6)
            pygame.draw.rect(surface, (120, 220, 150),
                             (ux, uy, panel_w, uh), 2, border_radius=6)
            f_u = pygame.font.SysFont(None, 22)
            t = f_u.render('Unlocked', True, (190, 240, 200))
            surface.blit(t, (ux + 18, uy + 6))
            for i, line in enumerate(self.new_unlocks):
                t = f_l.render(f'+ {line}', True, C_WHITE)
                surface.blit(t, (ux + 22, uy + 30 + i * 22))

        # button + hint
        self._btn_new.update(pygame.mouse.get_pos())
        self._btn_new.draw(surface)
        fh = pygame.font.SysFont(None, 14)
        h = fh.render('[Enter / Space]', True, (140, 160, 180))
        surface.blit(h, h.get_rect(
            center=(self._btn_new.rect.centerx, self._btn_new.rect.top - 8)))

    @staticmethod
    def _clip(surface: pygame.Surface, max_w: int) -> pygame.Surface:
        if surface.get_width() <= max_w:
            return surface
        cropped = pygame.Surface((max_w, surface.get_height()), pygame.SRCALPHA)
        cropped.blit(surface, (0, 0))
        return cropped
