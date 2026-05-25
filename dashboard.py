"""
In-game tuning dashboard. Auto-generated from `tunables.py`.

Open with TAB or the ⚙ button. Closes with TAB / ESC / X / outside-click.
Game is paused while open so you can see effects after closing.
"""
import pygame
from typing import Callable

from constants import WINDOW_WIDTH, WINDOW_HEIGHT, C_WHITE
from tunables import Tunable, build_sections


PANEL_PAD_X = 80
PANEL_PAD_Y = 40
PANEL_W     = WINDOW_WIDTH  - 2 * PANEL_PAD_X
PANEL_H     = WINDOW_HEIGHT - 2 * PANEL_PAD_Y

ROW_H          = 30
SECTION_H      = 32
HEADER_H       = 52
FOOTER_H       = 56

CONTENT_TOP    = HEADER_H
CONTENT_BOTTOM = PANEL_H - FOOTER_H

C_PANEL_BG    = (24, 30, 48)
C_PANEL_BORD  = (80, 100, 140)
C_HEAD        = (40, 55, 85)
C_SECTION     = (60, 85, 130)
C_BTN         = (50, 70, 100)
C_BTN_HOVER   = (70, 95, 130)
C_SLIDER_BG   = (40, 50, 70)
C_SLIDER_FILL = (90, 170, 220)
C_VALUE_BG    = (35, 45, 65)


class Dashboard:
    def __init__(self):
        self.visible       = False
        self.sections      = build_sections()
        self.scroll        = 0
        self._max_scroll   = 0
        self.on_change: Callable[[], None] | None = None

        self._f_title   = pygame.font.SysFont(None, 30)
        self._f_section = pygame.font.SysFont(None, 22)
        self._f_row     = pygame.font.SysFont(None, 20)
        self._f_btn     = pygame.font.SysFont(None, 22)
        self._f_hint    = pygame.font.SysFont(None, 17)

        self._drag_tunable: Tunable | None = None
        self._drag_slider_rect: pygame.Rect | None = None

    # ── public ────────────────────────────────────────────────────────────────

    def toggle(self):
        self.visible = not self.visible
        self._drag_tunable = None

    # ── geometry ──────────────────────────────────────────────────────────────

    def _panel(self) -> pygame.Rect:
        return pygame.Rect(PANEL_PAD_X, PANEL_PAD_Y, PANEL_W, PANEL_H)

    def _close_btn(self) -> pygame.Rect:
        p = self._panel()
        return pygame.Rect(p.right - 38, p.top + 12, 28, 28)

    def _reset_btn(self) -> pygame.Rect:
        p = self._panel()
        return pygame.Rect(p.left + 16, p.bottom - 42, 180, 30)

    def _layout(self) -> tuple[list, int]:
        """Return ([(kind, y_abs, payload)], total_height)."""
        rows = []
        y = 0
        for name, tunables in self.sections.items():
            rows.append(('section', y, name))
            y += SECTION_H
            for t in tunables:
                rows.append(('row', y, t))
                y += ROW_H
            y += 8
        return rows, y

    def _row_geom(self, y_abs: int) -> dict:
        p        = self._panel()
        cx       = p.left + 14
        cw       = p.width - 28 - 12   # leave room for scrollbar
        label_x  = cx + 4
        slider_w = 220
        plus_x   = cx + cw - 30
        value_x  = plus_x - 80
        minus_x  = value_x - 30
        slider_x = minus_x - slider_w - 12
        sy       = p.top + CONTENT_TOP + y_abs - self.scroll
        return dict(
            label_x = label_x,
            screen_y= sy,
            slider  = pygame.Rect(slider_x, sy + 7, slider_w, 14),
            minus   = pygame.Rect(minus_x,  sy + 3, 26, 24),
            value   = pygame.Rect(value_x,  sy + 3, 74, 24),
            plus    = pygame.Rect(plus_x,   sy + 3, 26, 24),
        )

    def _row_visible(self, sy: int) -> bool:
        p = self._panel()
        return (p.top + CONTENT_TOP - ROW_H < sy < p.top + CONTENT_BOTTOM)

    # ── events ────────────────────────────────────────────────────────────────

    def handle_event(self, event: pygame.event.Event) -> bool:
        if not self.visible:
            if event.type == pygame.KEYDOWN and event.key == pygame.K_TAB:
                self.toggle()
                return True
            return False

        if event.type == pygame.KEYDOWN:
            if event.key in (pygame.K_TAB, pygame.K_ESCAPE):
                self.toggle()
            return True

        if event.type == pygame.MOUSEWHEEL:
            self.scroll = max(0, min(self._max_scroll, self.scroll - event.y * 36))
            return True

        mpos = pygame.mouse.get_pos()

        if event.type == pygame.MOUSEMOTION and self._drag_tunable:
            self._apply_slider_drag(mpos[0])
            return True

        if event.type == pygame.MOUSEBUTTONUP and event.button == 1:
            self._drag_tunable = None
            self._drag_slider_rect = None
            return True

        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            # close
            if self._close_btn().collidepoint(mpos):
                self.toggle()
                return True
            # reset all
            if self._reset_btn().collidepoint(mpos):
                self._reset_all()
                return True
            # click outside panel closes
            if not self._panel().collidepoint(mpos):
                self.toggle()
                return True

            # row interactions
            rows, _ = self._layout()
            for kind, y_abs, payload in rows:
                if kind != 'row':
                    continue
                g = self._row_geom(y_abs)
                if not self._row_visible(g['screen_y']):
                    continue
                t: Tunable = payload
                if g['minus'].collidepoint(mpos):
                    self._step(t, -1); return True
                if g['plus'].collidepoint(mpos):
                    self._step(t, +1); return True
                if g['slider'].collidepoint(mpos):
                    self._drag_tunable = t
                    self._drag_slider_rect = g['slider']
                    self._apply_slider_drag(mpos[0])
                    return True

            return True

        return True   # consume everything while open

    def tick(self, dt: float):
        pass

    # ── mutation ──────────────────────────────────────────────────────────────

    def _step(self, t: Tunable, direction: int):
        t.set(t.get() + direction * t.step)
        self._notify()

    def _apply_slider_drag(self, mouse_x: int):
        if not self._drag_tunable or not self._drag_slider_rect:
            return
        r = self._drag_slider_rect
        ratio = max(0.0, min(1.0, (mouse_x - r.left) / r.width))
        t = self._drag_tunable
        t.set(t.vmin + ratio * (t.vmax - t.vmin))
        self._notify()

    def _reset_all(self):
        for tunables in self.sections.values():
            for t in tunables:
                t.reset()
        self._notify()

    def _notify(self):
        if self.on_change:
            self.on_change()

    # ── drawing ───────────────────────────────────────────────────────────────

    def draw(self, surface: pygame.Surface):
        if not self.visible:
            return

        # dim overlay
        overlay = pygame.Surface((WINDOW_WIDTH, WINDOW_HEIGHT), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, 180))
        surface.blit(overlay, (0, 0))

        p = self._panel()
        pygame.draw.rect(surface, C_PANEL_BG, p, border_radius=10)
        pygame.draw.rect(surface, C_PANEL_BORD, p, 2, border_radius=10)

        # header
        header = pygame.Rect(p.left, p.top, p.width, HEADER_H)
        pygame.draw.rect(surface, C_HEAD, header,
                         border_top_left_radius=10, border_top_right_radius=10)
        title = self._f_title.render('Dashboard — Game Tuning', True, C_WHITE)
        surface.blit(title, title.get_rect(midleft=(p.left + 18, p.top + 26)))
        hint = self._f_hint.render('TAB / ESC to close • Drag slider, click −/+, scroll to navigate',
                                    True, (140, 160, 200))
        surface.blit(hint, hint.get_rect(midright=(p.right - 56, p.top + 26)))

        # close X
        cb = self._close_btn()
        mpos = pygame.mouse.get_pos()
        pygame.draw.rect(surface, (180, 70, 70) if cb.collidepoint(mpos) else (140, 60, 60),
                         cb, border_radius=4)
        pygame.draw.line(surface, C_WHITE, (cb.left+7, cb.top+7), (cb.right-7, cb.bottom-7), 2)
        pygame.draw.line(surface, C_WHITE, (cb.left+7, cb.bottom-7), (cb.right-7, cb.top+7), 2)

        # content (clipped)
        content_rect = pygame.Rect(p.left, p.top + CONTENT_TOP,
                                    p.width, CONTENT_BOTTOM - CONTENT_TOP)
        old_clip = surface.get_clip()
        surface.set_clip(content_rect)

        rows, total_h = self._layout()
        self._max_scroll = max(0, total_h - (CONTENT_BOTTOM - CONTENT_TOP))
        if self.scroll > self._max_scroll:
            self.scroll = self._max_scroll

        for kind, y_abs, payload in rows:
            sy = p.top + CONTENT_TOP + y_abs - self.scroll
            if sy > content_rect.bottom or sy + ROW_H < content_rect.top:
                continue
            if kind == 'section':
                self._draw_section(surface, sy, payload, p)
            else:
                self._draw_row(surface, y_abs, payload, mpos)

        surface.set_clip(old_clip)

        # footer
        footer = pygame.Rect(p.left, p.bottom - FOOTER_H, p.width, FOOTER_H)
        pygame.draw.rect(surface, C_HEAD, footer,
                         border_bottom_left_radius=10,
                         border_bottom_right_radius=10)
        rb = self._reset_btn()
        rb_hov = rb.collidepoint(mpos)
        pygame.draw.rect(surface, (160, 80, 80) if rb_hov else (110, 55, 55), rb, border_radius=4)
        rb_lbl = self._f_btn.render('Reset to Defaults', True, C_WHITE)
        surface.blit(rb_lbl, rb_lbl.get_rect(center=rb.center))

        # right side hint
        info = self._f_hint.render('Tweaks apply immediately. New enemies use new HP/speed.',
                                    True, (140, 160, 200))
        surface.blit(info, info.get_rect(midright=(p.right - 16, footer.centery)))

        # scrollbar
        if self._max_scroll > 0:
            sbx = p.right - 10
            sby = p.top + CONTENT_TOP + 4
            sbh = (CONTENT_BOTTOM - CONTENT_TOP) - 8
            thumb_h = max(24, sbh * ((CONTENT_BOTTOM - CONTENT_TOP) / total_h))
            thumb_y = sby + (sbh - thumb_h) * (self.scroll / self._max_scroll)
            pygame.draw.rect(surface, (40, 50, 70), (sbx, sby, 4, sbh), border_radius=2)
            pygame.draw.rect(surface, (140, 160, 200), (sbx, thumb_y, 4, thumb_h), border_radius=2)

    def _draw_section(self, surface, sy, name, p):
        rect = pygame.Rect(p.left + 10, sy + 4, p.width - 28, SECTION_H - 10)
        pygame.draw.rect(surface, C_SECTION, rect, border_radius=4)
        txt = self._f_section.render(name, True, C_WHITE)
        surface.blit(txt, txt.get_rect(midleft=(rect.left + 12, rect.centery)))

    def _draw_row(self, surface, y_abs, t: Tunable, mpos):
        g = self._row_geom(y_abs)
        sy = g['screen_y']

        # label
        lbl = self._f_row.render(t.label, True, C_WHITE)
        surface.blit(lbl, lbl.get_rect(midleft=(g['label_x'], sy + ROW_H // 2)))

        # slider
        s = g['slider']
        pygame.draw.rect(surface, C_SLIDER_BG, s, border_radius=4)
        ratio = (t.get() - t.vmin) / max(1e-9, (t.vmax - t.vmin))
        ratio = max(0.0, min(1.0, ratio))
        fill_w = int(s.width * ratio)
        if fill_w > 0:
            pygame.draw.rect(surface, C_SLIDER_FILL,
                              (s.x, s.y, fill_w, s.height), border_radius=4)
        thumb_x = s.x + fill_w
        pygame.draw.circle(surface, C_WHITE, (thumb_x, s.centery), 7)
        pygame.draw.circle(surface, (60, 80, 110), (thumb_x, s.centery), 7, 1)

        # − button
        m = g['minus']
        hov = m.collidepoint(mpos)
        pygame.draw.rect(surface, C_BTN_HOVER if hov else C_BTN, m, border_radius=3)
        ml = self._f_btn.render('-', True, C_WHITE)
        surface.blit(ml, ml.get_rect(center=m.center))

        # value
        v = g['value']
        pygame.draw.rect(surface, C_VALUE_BG, v, border_radius=3)
        vl = self._f_row.render(t.display(), True, C_WHITE)
        surface.blit(vl, vl.get_rect(center=v.center))

        # + button
        pb = g['plus']
        hov = pb.collidepoint(mpos)
        pygame.draw.rect(surface, C_BTN_HOVER if hov else C_BTN, pb, border_radius=3)
        pl = self._f_btn.render('+', True, C_WHITE)
        surface.blit(pl, pl.get_rect(center=pb.center))
