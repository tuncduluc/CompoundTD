import pygame
from constants import (
    WINDOW_WIDTH, WINDOW_HEIGHT,
    SIDEBAR_X, SIDEBAR_WIDTH,
    GRID_Y, GRID_HEIGHT,
    TOWER_DATA, TOWER_ORDER, TILE_SIZE,
    C_SIDEBAR, C_TOPBAR, C_WHITE, C_GOLD_COL, C_LIVES_COL, C_WAVE_COL,
    C_BTN, C_BTN_HOVER, C_BTN_SEL, C_BTN_DIS,
    C_DANGER, C_SUCCESS, C_WARNING, C_GREY,
    STARTING_LIVES,
)


class Button:
    def __init__(self, rect: pygame.Rect, label: str,
                 color=C_BTN, hover_color=C_BTN_HOVER,
                 disabled_color=C_BTN_DIS,
                 font_size: int = 16):
        self.rect         = rect
        self.label        = label
        self.color        = color
        self.hover_color  = hover_color
        self.disabled_color = disabled_color
        self._font        = pygame.font.SysFont(None, font_size)
        self.disabled     = False
        self.hovered      = False

    def handle_event(self, event: pygame.event.Event) -> bool:
        """Return True on click."""
        if self.disabled:
            return False
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            return self.rect.collidepoint(event.pos)
        return False

    def update(self, mouse_pos):
        self.hovered = self.rect.collidepoint(mouse_pos) and not self.disabled

    def draw(self, surface: pygame.Surface, selected: bool = False):
        if self.disabled:
            col = self.disabled_color
        elif selected:
            col = C_BTN_SEL
        elif self.hovered:
            col = self.hover_color
        else:
            col = self.color

        pygame.draw.rect(surface, col, self.rect, border_radius=4)
        pygame.draw.rect(surface, (80, 100, 130), self.rect, 1, border_radius=4)

        txt = self._font.render(self.label, True, C_WHITE if not self.disabled else C_GREY)
        surface.blit(txt, txt.get_rect(center=self.rect.center))


class Sidebar:
    def __init__(self):
        self._font_lg  = pygame.font.SysFont(None, 22)
        self._font_md  = pygame.font.SysFont(None, 18)
        self._font_sm  = pygame.font.SysFont(None, 15)

        self.selected_type: str | None = None   # tower type chosen for placement
        self.inspected_tower = None             # placed Tower being inspected

        # drafted_roster: None means "show all" (back-compat default).
        # Game sets this from RunState when entering PLAYING so the build menu
        # only exposes blueprints the player drafted for this run.
        self.drafted_roster: list[str] | None = None

        self._btn_w  = SIDEBAR_WIDTH - 20
        self._btn_h  = 38
        self._btn_x  = SIDEBAR_X + 10
        self._btn_y0 = GRID_Y + 10

        self._tower_btns: dict[str, Button] = {}
        for i, ttype in enumerate(TOWER_ORDER):
            td   = TOWER_DATA[ttype]
            lbl  = f"{td['name']}  ${td['cost']}"
            rect = pygame.Rect(self._btn_x,
                               self._btn_y0 + i * (self._btn_h + 4),
                               self._btn_w, self._btn_h)
            self._tower_btns[ttype] = Button(rect, lbl, font_size=17)
        # convenience for layout calls below
        btn_w, btn_h, btn_x, btn_y0 = self._btn_w, self._btn_h, self._btn_x, self._btn_y0

        # action buttons for inspected tower
        upg_y = btn_y0 + len(TOWER_ORDER) * (btn_h + 4) + 110
        self._btn_upgrade = Button(
            pygame.Rect(btn_x, upg_y, btn_w, 34),
            'Upgrade', color=(45, 95, 60), hover_color=(60, 130, 80), font_size=17
        )
        self._btn_sell = Button(
            pygame.Rect(btn_x, upg_y + 40, btn_w, 34),
            'Sell', color=(95, 45, 45), hover_color=(140, 60, 60), font_size=17
        )

        # speed and wave buttons in top bar area
        self._btn_wave = Button(
            pygame.Rect(WINDOW_WIDTH - 160, 8, 150, 44),
            'Send Wave!', color=(45, 100, 60), hover_color=(60, 140, 80), font_size=18
        )
        self._btn_speed = Button(
            pygame.Rect(WINDOW_WIDTH - 320, 8, 100, 44),
            '► 1x', color=(50, 50, 80), hover_color=(70, 70, 110), font_size=18
        )
        self._btn_reset = Button(
            pygame.Rect(WINDOW_WIDTH - 430, 8, 100, 44),
            'Reset', color=(110, 50, 50), hover_color=(160, 70, 70), font_size=18
        )
        self._btn_tune = Button(
            pygame.Rect(WINDOW_WIDTH - 540, 8, 100, 44),
            'Tune  [Tab]', color=(45, 60, 95), hover_color=(65, 85, 130), font_size=16
        )

        # confirmation state for reset
        self._reset_confirm_t: float = 0.0   # >0 means waiting for confirm click

        self.speed_mult: float = 1.0

    # ── public API ────────────────────────────────────────────────────────────

    def select_type(self, ttype: str | None):
        self.selected_type = ttype
        self.inspected_tower = None

    def inspect(self, tower):
        self.inspected_tower = tower
        self.selected_type   = None

    def deselect(self):
        self.selected_type   = None
        self.inspected_tower = None

    def tick(self, dt: float):
        if self._reset_confirm_t > 0:
            self._reset_confirm_t -= dt

    def _active_tower_types(self) -> list[str]:
        """Order of buttons to show. Drafted roster gates this when set.

        Dedupes while preserving insertion order — wave rewards may add a
        duplicate blueprint (e.g. two 'H' picks); the build menu still shows
        one button per unique type. The roster itself keeps the duplicates
        for things like multi-Cu tripwire fences (Step 3)."""
        if self.drafted_roster is not None:
            seen = set()
            out: list[str] = []
            for t in self.drafted_roster:
                if t not in seen:
                    seen.add(t)
                    out.append(t)
            return out
        return list(TOWER_ORDER)

    # ── event handling ────────────────────────────────────────────────────────

    def handle_event(self, event: pygame.event.Event, gold: int) -> str | None:
        """
        Returns an action string or None:
          'select:<type>'    tower type chosen for placement
          'deselect'
          'upgrade'
          'sell'
          'send_wave'
          'speed_toggle'
        """
        mouse_pos = pygame.mouse.get_pos()

        # speed toggle
        if self._btn_speed.handle_event(event):
            return 'speed_toggle'

        # wave button
        if self._btn_wave.handle_event(event):
            return 'send_wave'

        # reset — two-click confirm to prevent misclicks
        if self._btn_reset.handle_event(event):
            if self._reset_confirm_t > 0:
                self._reset_confirm_t = 0.0
                return 'reset'
            self._reset_confirm_t = 3.0   # 3s window to confirm
            return None

        # tune (dashboard)
        if self._btn_tune.handle_event(event):
            return 'open_dashboard'

        # tower type buttons — only the ones drafted for this run
        for ttype in self._active_tower_types():
            btn = self._tower_btns.get(ttype)
            if btn is None:
                continue
            if btn.handle_event(event):
                if self.selected_type == ttype:
                    return 'deselect'
                return f'select:{ttype}'

        # upgrade / sell (only shown when a tower is inspected)
        if self.inspected_tower:
            if self._btn_upgrade.handle_event(event):
                return 'upgrade'
            if self._btn_sell.handle_event(event):
                return 'sell'

        return None

    # ── drawing ───────────────────────────────────────────────────────────────

    def update_and_draw(self, surface: pygame.Surface, gold: int,
                        lives: int, wave_num: int, total_waves: int,
                        wave_in_progress: bool, can_send: bool):
        mouse_pos = pygame.mouse.get_pos()

        # ── top bar ──────────────────────────────────────────────────────────
        pygame.draw.rect(surface, C_TOPBAR, (0, 0, WINDOW_WIDTH, GRID_Y))

        # lives
        self._draw_icon_text(surface, '♥', C_LIVES_COL,
                             f'{lives}', C_WHITE, 14, GRID_Y // 2)
        # gold
        self._draw_icon_text(surface, '●', C_GOLD_COL,
                             f'{gold}', C_WHITE, 120, GRID_Y // 2)
        # wave
        wave_txt = 'Ready' if wave_num == 0 else f'Wave {wave_num}/{total_waves}'
        wt = self._font_lg.render(wave_txt, True, C_WAVE_COL)
        surface.blit(wt, wt.get_rect(midleft=(240, GRID_Y // 2)))

        # speed button
        self._btn_speed.label = f'► {self.speed_mult:.0f}x'
        self._btn_speed.update(mouse_pos)
        self._btn_speed.draw(surface)

        # wave button
        self._btn_wave.disabled = not can_send or wave_in_progress
        self._btn_wave.update(mouse_pos)
        lbl = 'Wave in progress...' if wave_in_progress else (
              'All waves done!' if not can_send and not wave_in_progress else 'Send Wave!')
        self._btn_wave.label = lbl
        self._btn_wave.draw(surface)

        # reset button
        self._btn_reset.label = 'Confirm?' if self._reset_confirm_t > 0 else 'Reset'
        if self._reset_confirm_t > 0:
            self._btn_reset.color       = (180, 80, 40)
            self._btn_reset.hover_color = (220, 110, 60)
        else:
            self._btn_reset.color       = (110, 50, 50)
            self._btn_reset.hover_color = (160, 70, 70)
        self._btn_reset.update(mouse_pos)
        self._btn_reset.draw(surface)

        # tune button
        self._btn_tune.update(mouse_pos)
        self._btn_tune.draw(surface)

        # ── sidebar background ───────────────────────────────────────────────
        pygame.draw.rect(surface, C_SIDEBAR,
                         (SIDEBAR_X, GRID_Y, SIDEBAR_WIDTH, GRID_HEIGHT))
        pygame.draw.line(surface, (40, 55, 80),
                         (SIDEBAR_X, GRID_Y), (SIDEBAR_X, GRID_Y + GRID_HEIGHT), 2)

        # section title
        title = self._font_lg.render('── Towers ──', True, (160, 180, 210))
        surface.blit(title, title.get_rect(
            midtop=(SIDEBAR_X + SIDEBAR_WIDTH // 2, GRID_Y + 4)))

        # tower buttons — only those in the drafted roster; rect positions are
        # re-laid-out sequentially so there are no gaps from undrafted slots.
        active = self._active_tower_types()
        for i, ttype in enumerate(active):
            btn = self._tower_btns.get(ttype)
            if btn is None:
                continue
            btn.rect.y = self._btn_y0 + i * (self._btn_h + 4)
            td   = TOWER_DATA[ttype]
            btn.disabled = gold < td['cost']
            btn.update(mouse_pos)
            btn.draw(surface, selected=(self.selected_type == ttype))
            # small colour swatch
            r = pygame.Rect(btn.rect.right - 28, btn.rect.y + 9, 18, 18)
            pygame.draw.rect(surface, td['body_col'], r, border_radius=3)
            pygame.draw.rect(surface, (200, 200, 200), r, 1, border_radius=3)

        # ── description area ─────────────────────────────────────────────────
        desc_y = GRID_Y + len(active) * 42 + 20

        if self.selected_type:
            td  = TOWER_DATA[self.selected_type]
            self._draw_label(surface, td['name'], C_WHITE, SIDEBAR_X + 10, desc_y, 20)
            self._draw_label(surface, td['desc'], C_GREY, SIDEBAR_X + 10, desc_y + 22, 16)
            lines = [
                f"Dmg:   {td['damage']}",
                f"Range: {td['range']:.1f} tiles",
                f"Rate:  {td['atk_rate']:.1f}/s",
                f"Cost:  ${td['cost']}",
            ]
            for i, line in enumerate(lines):
                self._draw_label(surface, line, (190, 210, 190),
                                 SIDEBAR_X + 14, desc_y + 46 + i * 17, 16)
            self._draw_label(surface, 'Right-click to cancel',
                             (150, 150, 150), SIDEBAR_X + 10, desc_y + 126, 15)

        elif self.inspected_tower:
            t  = self.inspected_tower
            td = TOWER_DATA[t.ttype]
            self._draw_label(surface, f'{td["name"]}  Lv.{t.level}',
                             C_WHITE, SIDEBAR_X + 10, desc_y, 20)
            lines = [
                f"Dmg:   {t.damage:.0f}",
                f"Range: {t.range_t:.2f} tiles",
                f"Rate:  {t.atk_rate:.2f}/s",
                f"Sell:  ${t.sell_value()}",
            ]
            for i, line in enumerate(lines):
                self._draw_label(surface, line, (190, 210, 190),
                                 SIDEBAR_X + 14, desc_y + 24 + i * 17, 16)

            upg_cost = t.upgrade_cost()
            if upg_cost is not None:
                self._btn_upgrade.label   = f'Upgrade  ${upg_cost}'
                self._btn_upgrade.disabled = gold < upg_cost
            else:
                self._btn_upgrade.label   = 'Max Level'
                self._btn_upgrade.disabled = True

            self._btn_sell.label = f'Sell  ${t.sell_value()}'
            self._btn_upgrade.update(mouse_pos)
            self._btn_upgrade.draw(surface)
            self._btn_sell.update(mouse_pos)
            self._btn_sell.draw(surface)

        # ── help text at bottom ───────────────────────────────────────────────
        help_lines = [
            'Click grid → place tower',
            'Click tower → inspect',
            'Right-click → cancel',
        ]
        bottom = GRID_Y + GRID_HEIGHT - 12
        for i, line in enumerate(reversed(help_lines)):
            t = self._font_sm.render(line, True, (100, 110, 130))
            surface.blit(t, (SIDEBAR_X + 8, bottom - i * 15))

    # ── helpers ───────────────────────────────────────────────────────────────

    def _draw_icon_text(self, surface, icon, icon_col, text, text_col, x, cy):
        ic  = self._font_lg.render(icon, True, icon_col)
        surface.blit(ic, ic.get_rect(midleft=(x, cy)))
        tx  = self._font_lg.render(text, True, text_col)
        surface.blit(tx, tx.get_rect(midleft=(x + ic.get_width() + 4, cy)))

    def _draw_label(self, surface, text, color, x, y, size):
        f   = pygame.font.SysFont(None, size)
        txt = f.render(text, True, color)
        surface.blit(txt, (x, y))


class GameOverScreen:
    def __init__(self, win: bool):
        self._font_big = pygame.font.SysFont(None, 72)
        self._font_mid = pygame.font.SysFont(None, 36)
        self.win = win
        self._btn_restart = Button(
            pygame.Rect(WINDOW_WIDTH // 2 - 100, WINDOW_HEIGHT // 2 + 60, 200, 50),
            'Play Again', font_size=24
        )

    def handle_event(self, event) -> bool:
        return self._btn_restart.handle_event(event)

    def draw(self, surface: pygame.Surface):
        overlay = pygame.Surface((WINDOW_WIDTH, WINDOW_HEIGHT), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, 170))
        surface.blit(overlay, (0, 0))

        cx = WINDOW_WIDTH // 2
        cy = WINDOW_HEIGHT // 2

        if self.win:
            msg_col = (80, 220, 100)
            msg     = 'YOU WIN!'
            sub     = 'All waves survived!'
        else:
            msg_col = (220, 80, 80)
            msg     = 'GAME OVER'
            sub     = 'The enemy broke through!'

        mt = self._font_big.render(msg, True, msg_col)
        surface.blit(mt, mt.get_rect(center=(cx, cy - 40)))
        st = self._font_mid.render(sub, True, C_WHITE)
        surface.blit(st, st.get_rect(center=(cx, cy + 10)))

        self._btn_restart.update(pygame.mouse.get_pos())
        self._btn_restart.draw(surface)
