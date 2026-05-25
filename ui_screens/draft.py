"""
Per-wave element draft screen (Step 2.5).

Triggered after waves in DRAFT_TRIGGER_WAVES clear (W2/5/8/11/14/17 by
default). Offers DRAFT_OFFER_SIZE elements from the unlocked pool minus the
player's current roster; the player picks DRAFT_PICK_SIZE. Each draft grants
REROLLS_PER_DRAFT single-slot rerolls that exclude the just-shown element
(preserves decision weight — see 2026-05-23 lock).

When the pool minus the roster is empty the screen is never shown — Game
gates entry on a non-empty offer set.
"""
import random
import pygame
import constants as C
from constants import (
    WINDOW_WIDTH, WINDOW_HEIGHT,
    GRID_X, GRID_Y, GRID_WIDTH, GRID_HEIGHT,
    TOWER_DATA,
    C_TOPBAR, C_WHITE, C_GREY, C_GOLD_COL,
)
from ui import Button


class DraftScreen:
    def __init__(self, pool: list[str], wave_just_cleared: int):
        self.pool = list(pool)
        self.offer_n = min(C.DRAFT_OFFER_SIZE, len(self.pool))
        self.wave_just_cleared = wave_just_cleared
        self.offered: list[str] = random.sample(self.pool, self.offer_n)

        self.selected_idx: int | None = None
        self.rerolls_left: int        = C.REROLLS_PER_DRAFT
        self.picked: str | None       = None
        self.done                     = False

        # ── card layout ─────────────────────────────────────────────────────
        card_w, card_h, gap = 200, 290, 28
        total_w = card_w * self.offer_n + gap * max(0, self.offer_n - 1)
        start_x = GRID_X + (GRID_WIDTH - total_w) // 2
        cy = GRID_Y + (GRID_HEIGHT - card_h) // 2 - 36
        self._cards: list[pygame.Rect] = [
            pygame.Rect(start_x + i * (card_w + gap), cy, card_w, card_h)
            for i in range(self.offer_n)
        ]

        # ── action buttons ──────────────────────────────────────────────────
        bw, bh, bgap = 200, 46, 24
        bx = (WINDOW_WIDTH - (bw * 2 + bgap)) // 2
        by = cy + card_h + 30
        self._btn_reroll = Button(
            pygame.Rect(bx, by, bw, bh), 'Reroll',
            color=(70, 60, 100), hover_color=(100, 85, 140), font_size=22,
        )
        self._btn_take = Button(
            pygame.Rect(bx + bw + bgap, by, bw, bh), 'Take',
            color=(45, 100, 60), hover_color=(60, 140, 80), font_size=22,
        )

    # ── event ─────────────────────────────────────────────────────────────
    def handle_event(self, event) -> bool:
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            for i, rect in enumerate(self._cards):
                if rect.collidepoint(event.pos):
                    self.selected_idx = i
                    return False

        if self._btn_reroll.handle_event(event):
            self._do_reroll()
            return False
        if self._btn_take.handle_event(event):
            return self._try_take()

        if event.type == pygame.KEYDOWN:
            if event.key in (pygame.K_RETURN, pygame.K_SPACE):
                return self._try_take()
            if event.key == pygame.K_r:
                self._do_reroll()
            if pygame.K_1 <= event.key <= pygame.K_9:
                idx = event.key - pygame.K_1
                if idx < self.offer_n:
                    self.selected_idx = idx
        return False

    def _try_take(self) -> bool:
        if self.selected_idx is None:
            return False
        self.picked = self.offered[self.selected_idx]
        self.done = True
        return True

    def _do_reroll(self):
        """Redraw the selected slot from pool − other-shown-slots − (when
        REROLL_EXCLUDES_PREVIOUS is set) the just-shown element. If exclusions
        leave the candidate set empty the reroll is a no-op and the use is NOT
        consumed — burning a reroll without changing the slot would feel
        awful and the spec's only requirement is to not crash."""
        if self.rerolls_left <= 0 or self.selected_idx is None:
            return
        idx = self.selected_idx
        showing = {t for j, t in enumerate(self.offered) if j != idx}
        candidates = [t for t in self.pool if t not in showing]
        if C.REROLL_EXCLUDES_PREVIOUS:
            candidates = [t for t in candidates if t != self.offered[idx]]
        if not candidates:
            return
        self.offered[idx] = random.choice(candidates)
        self.rerolls_left -= 1

    # ── draw ──────────────────────────────────────────────────────────────
    def draw(self, surface: pygame.Surface):
        overlay = pygame.Surface((WINDOW_WIDTH, WINDOW_HEIGHT), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, 160))
        surface.blit(overlay, (0, 0))

        # top bar
        pygame.draw.rect(surface, C_TOPBAR, (0, 0, WINDOW_WIDTH, GRID_Y))
        f = pygame.font.SysFont(None, 36)
        title = f.render(f'Wave {self.wave_just_cleared} cleared — draft an element',
                         True, C_WHITE)
        surface.blit(title, title.get_rect(midleft=(20, GRID_Y // 2)))
        f2 = pygame.font.SysFont(None, 18)
        hint = '[1-9] select  •  [R] reroll selected slot  •  [Enter] take'
        sub = f2.render(hint, True, (180, 200, 220))
        surface.blit(sub, sub.get_rect(midright=(WINDOW_WIDTH - 20, GRID_Y // 2)))

        for i, rect in enumerate(self._cards):
            self._draw_card(surface, rect, self.offered[i],
                            selected=(self.selected_idx == i))

        mpos = pygame.mouse.get_pos()
        self._btn_reroll.label    = f'Reroll  ({self.rerolls_left})'
        self._btn_reroll.disabled = (self.rerolls_left <= 0
                                     or self.selected_idx is None)
        self._btn_reroll.update(mpos)
        self._btn_reroll.draw(surface)

        self._btn_take.disabled = (self.selected_idx is None)
        self._btn_take.update(mpos)
        self._btn_take.draw(surface)

    def _draw_card(self, surface, rect, ttype, selected: bool):
        td = TOWER_DATA[ttype]
        bg  = (50, 95, 65)   if selected else (35, 50, 75)
        brd = (120, 220, 150) if selected else (90, 130, 175)
        pygame.draw.rect(surface, bg,  rect, border_radius=6)
        pygame.draw.rect(surface, brd, rect, 3, border_radius=6)

        x, y = rect.x + 14, rect.y + 14
        f_name = pygame.font.SysFont(None, 28)
        surface.blit(f_name.render(td['name'], True, C_WHITE), (x, y)); y += 32

        swatch = pygame.Rect(x, y, rect.width - 28, 56)
        pygame.draw.rect(surface, td['body_col'], swatch, border_radius=4)
        pygame.draw.rect(surface, td['acc_col'],  swatch, 2, border_radius=4)
        y = swatch.bottom + 14

        f_body = pygame.font.SysFont(None, 19)
        for line in (
            f"Dmg:   {td['damage']}",
            f"Range: {td['range']:.1f}",
            f"Rate:  {td['atk_rate']:.1f}/s",
        ):
            surface.blit(f_body.render(line, True, (200, 220, 200)), (x, y))
            y += 22

        f_cost = pygame.font.SysFont(None, 22)
        surface.blit(f_cost.render(f"${td['cost']}", True, C_GOLD_COL), (x, y))
        y += 26

        f_desc = pygame.font.SysFont(None, 16)
        surface.blit(f_desc.render(td['desc'], True, C_GREY), (x, y))
