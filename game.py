import math
import sys
import pygame
import constants as C       # live-read tunables (STARTING_GOLD, STARTING_LIVES)
from constants import (
    WINDOW_WIDTH, WINDOW_HEIGHT, FPS,
    GRID_X, GRID_Y, GRID_WIDTH, GRID_HEIGHT,
    SIDEBAR_X, SIDEBAR_WIDTH,
    START_POS, END_POS, TILE_SIZE,
    TOWER_TILES,
    C_BG, C_WHITE, C_GOLD_COL, C_DANGER,
    TOWER_DATA, TOWER_ORDER, UPGRADE_COST_MULTS, MERGE_RECIPES,
    PLACE_ON_RECIPES,
)
from grid import Grid
from tower import Tower
from enemy import Enemy
from projectile import Projectile, Explosion
from wave_manager import WaveManager
from ui import Sidebar
from dashboard import Dashboard
from ground_effect import GroundEffect, place_tower_patches, remove_tower_patches
import maps
from meta import MetaState
from run_state import RunState
from ui_screens.map_reveal import MapRevealScreen
from ui_screens.draft import DraftScreen
from ui_screens.run_end import RunEndScreen


# Run-loop states. Driven by Game.state.
#   MAP_REVEAL → PLAYING ↔ DRAFT → RUN_END
# DRAFT fires only after waves in C.DRAFT_TRIGGER_WAVES clear (Step 2.5);
# all other wave-clears return straight to PLAYING with the kill+clear bonus.
STATE_MAP_REVEAL = 'map_reveal'
STATE_PLAYING    = 'playing'
STATE_DRAFT      = 'draft'
STATE_RUN_END    = 'run_end'


class Game:
    def __init__(self, screen: pygame.Surface):
        self.screen = screen
        self.clock  = pygame.time.Clock()
        self._last_map_name: str | None = None

        # Meta state spans runs — load once at boot, save after each run end.
        self.meta = MetaState()
        self.meta.load()

        # Run state spans the entire Game lifetime; start_new_run rebinds per-run fields.
        self.rs = RunState()
        # newly unlocked items from the most recent run, surfaced on RunEndScreen
        self._new_unlocks: list[str] = []
        self._reset()
        # dashboard lives across resets so tweaks persist
        self.dashboard = Dashboard()
        self.dashboard.on_change = self._on_tunable_change

    def _reset(self):
        Enemy._id_counter = 0   # fresh IDs each session
        # Pick a map for this run. Meta unlocks gate the pool; no-repeat-vs-last-run.
        self.map_data       = maps.pick_random_map(
            exclude_name=self._last_map_name,
            allowed_names=self.meta.unlocked_maps,
        )
        self._last_map_name = self.map_data['name']
        self.grid           = Grid(self.map_data)
        self.enemies:  list[Enemy]      = []
        self.towers:   dict             = {}   # (row,col) -> Tower
        self.projs:    list[Projectile] = []
        self.explosions: list[Explosion]= []
        self.ground_effects: list[GroundEffect] = []  # Methane patches, future zones

        self.wave_mgr = WaveManager(self.grid)
        self.sidebar  = Sidebar()

        # Per-run state lives in RunState. start_new_run resets gold, lives,
        # drafted roster, and run-stats counters.
        self.rs.start_new_run(self.map_data)

        self._hovered_cell: tuple | None = None
        self._placing_valid: bool        = False

        self._game_over = False
        self._game_won  = False

        # floating text notifications
        self._floats: list = []   # [(text, x, y, timer, color)]

        # Run starts on the map reveal screen. _enter_state() owns transitions.
        self._screen: object | None = None
        self._enter_state(STATE_MAP_REVEAL)

    # ── state machine ─────────────────────────────────────────────────────────

    def _enter_state(self, new_state: str):
        self.state = new_state
        if new_state == STATE_MAP_REVEAL:
            self._screen = MapRevealScreen(self.map_data)
        elif new_state == STATE_PLAYING:
            self._screen = None
            # build-menu gating: sidebar only shows drafted blueprints
            self.sidebar.drafted_roster = list(self.rs.drafted_roster)
        elif new_state == STATE_DRAFT:
            self._screen = DraftScreen(
                pool=self._undrafted_pool(),
                wave_just_cleared=self.wave_mgr.wave_number,
            )
        elif new_state == STATE_RUN_END:
            # win flag and _new_unlocks are set by _trigger_win/_trigger_game_over
            self._screen = RunEndScreen(
                win=self._game_won,
                run_state=self.rs,
                new_unlocks=list(self._new_unlocks),
            )
        else:
            raise ValueError(f'unknown state: {new_state}')

    # ── main entry point ──────────────────────────────────────────────────────

    def run(self):
        while True:
            dt = self.clock.tick(FPS) / 1000.0
            dt = min(dt, 0.05)    # cap large deltas

            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    pygame.quit()
                    sys.exit()
                self._handle_event(event)

            # Only PLAYING ticks the simulation. Dashboard pauses everything.
            if self.state == STATE_PLAYING and not self.dashboard.visible:
                self._update(dt)

            self._draw()

    # ── input ─────────────────────────────────────────────────────────────────

    def _handle_event(self, event: pygame.event.Event):
        # dashboard gets first dibs (TAB toggles; consumes events while open)
        if self.dashboard.handle_event(event):
            return

        if self.state == STATE_RUN_END:
            if self._screen and self._screen.handle_event(event):
                self._reset()  # back to MAP_REVEAL with a fresh run
            return

        # Other non-PLAYING states route events to their screen.
        if self.state == STATE_MAP_REVEAL:
            if self._screen and self._screen.handle_event(event):
                # Step 2.5: no initial draft — H is pre-loaded by RunState.
                self._enter_state(STATE_PLAYING)
            return

        if self.state == STATE_DRAFT:
            if self._screen and self._screen.handle_event(event):
                self.rs.add_to_roster(self._screen.picked)
                self.sidebar.drafted_roster = list(self.rs.drafted_roster)
                self._enter_state(STATE_PLAYING)
            return

        # ── STATE_PLAYING from here down ──
        action = self.sidebar.handle_event(event, self.rs.gold)
        if action:
            self._handle_sidebar_action(action)
            return

        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE:
                self.sidebar.deselect()

        if event.type == pygame.MOUSEBUTTONDOWN:
            if event.button == 3:   # right-click
                self.sidebar.deselect()
            elif event.button == 1:
                mx, my = event.pos
                cell = self.grid.pixel_to_grid(mx, my)
                if cell:
                    self._handle_grid_click(cell)

    def _draftable_pool(self) -> list[str]:
        """Tower types currently unlocked in meta, in TOWER_DATA insertion order
        so card layouts stay deterministic-ish per session."""
        return [t for t in TOWER_DATA.keys() if t in self.meta.unlocked_blueprints]

    def _undrafted_pool(self) -> list[str]:
        """Draftable elements the player doesn't yet own. Drives DraftScreen
        offers; gates whether STATE_DRAFT is entered at all on a trigger wave
        (empty pool = skip the screen)."""
        owned = set(self.rs.drafted_roster)
        return [t for t in self._draftable_pool() if t not in owned]

    def _on_tunable_change(self):
        # refresh all existing towers so dashboard tweaks apply immediately
        for t in self.towers.values():
            t.refresh_stats()

    def _reroute_enemies(self):
        """Recompute shortest path for all ground enemies after the maze changes."""
        path_blocked = self.grid.path_blocked()
        for e in self.enemies:
            e.reroute(path_blocked)

    def _handle_sidebar_action(self, action: str):
        if action.startswith('select:'):
            ttype = action.split(':')[1]
            self.sidebar.select_type(ttype)
        elif action == 'deselect':
            self.sidebar.deselect()
        elif action == 'upgrade':
            t = self.sidebar.inspected_tower
            if t:
                cost = t.upgrade_cost()
                if cost is not None and self.rs.gold >= cost:
                    self.rs.gold -= cost
                    t.upgrade()
                    self._float(f'+Lv{t.level}', t.px, t.py - 20, (255, 230, 0))
        elif action == 'sell':
            t = self.sidebar.inspected_tower
            if t:
                val = t.sell_value()
                self.rs.gold += val
                self.grid.remove(t.row, t.col)
                key = (t.row, t.col)
                if key in self.towers:
                    del self.towers[key]
                remove_tower_patches(t, self.ground_effects)
                self._float(f'+${val}', t.px, t.py - 20, (80, 220, 100))
                self.sidebar.deselect()
                self._reroute_enemies()
        elif action == 'send_wave':
            self.wave_mgr.start_wave()
        elif action == 'speed_toggle':
            speeds = [1.0, 2.0, 3.0]
            idx = speeds.index(self.sidebar.speed_mult)
            self.sidebar.speed_mult = speeds[(idx + 1) % len(speeds)]
        elif action == 'reset':
            self._reset()
        elif action == 'open_dashboard':
            self.dashboard.toggle()

    def _handle_grid_click(self, cell: tuple):
        row, col = cell

        # clicking on any tile of an existing tower's 2x2 footprint.
        # Try place-on (Na on Water → NaOH bomb), then merge, then inspect.
        for (tr, tc), t in self.towers.items():
            if tr <= row < tr + TOWER_TILES and tc <= col < tc + TOWER_TILES:
                if self.sidebar.selected_type:
                    if self._try_place_on(t):
                        return
                    if self._try_merge(t):
                        return
                self.sidebar.inspect(t)
                return

        # placing a tower
        if self.sidebar.selected_type:
            ttype = self.sidebar.selected_type
            td    = TOWER_DATA[ttype]
            if self.rs.gold < td['cost']:
                self._float('Not enough gold!', SIDEBAR_X + 80, GRID_Y + 20,
                            (220, 80, 80), 1.5)
                return
            if self.grid.place(row, col):
                t = self._spawn_tower(row, col, ttype)
                self.rs.gold -= td['cost']
                self.rs.towers_built += 1
                self._float(f'-${td["cost"]}', t.px, t.py - 20,
                            (255, 140, 0))
                self._reroute_enemies()
            else:
                self._float('Blocked!', SIDEBAR_X + 80, GRID_Y + 40,
                            (220, 80, 80), 1.2)
        else:
            # nothing selected – deselect inspected tower
            self.sidebar.deselect()

    def _spawn_tower(self, row: int, col: int, ttype: str) -> Tower:
        """Tower creation + any per-type side-effects (ground-effect patches)."""
        t = Tower(row, col, ttype,
                  self.enemies, self.projs, self.explosions)
        self.towers[(row, col)] = t
        place_tower_patches(t, self.grid, self.ground_effects)
        return t

    def _try_place_on(self, target: Tower) -> bool:
        """Place-on (Na on Water → NaOH bomb). Distinct from merge: the placed
        element triggers a one-shot action instead of spawning a new tower.
        Returns True if the click was handled (action ran OR was blocked)."""
        new_ttype = self.sidebar.selected_type
        action = PLACE_ON_RECIPES.get((new_ttype, target.ttype))
        if action is None:
            return False
        handler = self._PLACE_ON_HANDLERS.get(action)
        if handler is None:
            return False
        return handler(self, target)

    def _do_naoh_bomb(self, water_tower: Tower) -> bool:
        """Na placed on Water: AoE detonation that scales with adjacent Water
        mass, then leaves an NaOH terrain blocker on the Water's footprint."""
        na_cost = TOWER_DATA['Na']['cost']
        if self.rs.gold < na_cost:
            self._float('Not enough gold!', SIDEBAR_X + 80, GRID_Y + 20,
                        (220, 80, 80), 1.5)
            return True

        adjacent_water = self._count_adjacent_water(water_tower)
        bomb_dmg = C.NAOH_BOMB_DAMAGE * (1.0 + C.NAOH_BOMB_WATER_SCALING * adjacent_water)
        radius_px = C.NAOH_BOMB_RADIUS * TILE_SIZE

        gold = 0
        for e in self.enemies:
            if not e.alive:
                continue
            if math.hypot(e.x - water_tower.px, e.y - water_tower.py) > radius_px:
                continue
            was_alive = e.alive
            e.take_damage(bomb_dmg, 'Chemical')
            if was_alive and not e.alive:
                gold += e.reward
        if gold:
            self.rs.gold        += gold
            self.rs.gold_earned += gold

        self.explosions.append(Explosion(water_tower.px, water_tower.py, radius_px))

        # Consume the Water tower and lay down NaOH terrain across its
        # footprint. Grid auto-refreshes its A* path for the new geometry.
        anchor = (water_tower.row, water_tower.col)
        remove_tower_patches(water_tower, self.ground_effects)
        del self.towers[anchor]
        self.grid.remove(*anchor)
        footprint = [(anchor[0] + dr, anchor[1] + dc)
                     for dr in range(TOWER_TILES) for dc in range(TOWER_TILES)]
        self.grid.add_terrain_compound(footprint, 'NaOH')

        self.rs.gold -= na_cost
        bonus = f'  x{1 + 0.5*adjacent_water:.1f}' if adjacent_water else ''
        self._float(f'-${na_cost}  NaOH bomb!{bonus}', water_tower.px,
                    water_tower.py - 20, (255, 220, 120), 1.6)
        self._reroute_enemies()
        return True

    def _count_adjacent_water(self, water_tower: Tower) -> int:
        """Other Water towers whose 2×2 footprint is orthogonally adjacent
        to this one's. Diagonals don't count."""
        r, c = water_tower.row, water_tower.col
        candidates = [(r - TOWER_TILES, c), (r + TOWER_TILES, c),
                      (r, c - TOWER_TILES), (r, c + TOWER_TILES)]
        return sum(1 for anchor in candidates
                   if anchor in self.towers
                   and anchor != (r, c)
                   and self.towers[anchor].ttype == 'Water')

    _PLACE_ON_HANDLERS = {
        'naoh_bomb': _do_naoh_bomb,
    }

    def _try_merge(self, target: Tower) -> bool:
        """Try to merge an existing tower with the currently selected element.
        Both participants are consumed; new compound spawns on the target's
        tile. Returns True if a merge happened. Invalid pairs return False so
        the caller falls back to inspect (preserves old click behavior)."""
        new_ttype = self.sidebar.selected_type
        target_td = TOWER_DATA[target.ttype]
        new_td    = TOWER_DATA[new_ttype]

        # Only element-on-element merges are valid (compounds are dead-ends).
        if target_td.get('kind') != 'element' or new_td.get('kind') != 'element':
            return False
        if target.ttype == new_ttype:
            return False  # same-element placement isn't a merge

        compound_name = MERGE_RECIPES.get(frozenset([target.ttype, new_ttype]))
        if compound_name is None or compound_name not in TOWER_DATA:
            return False

        new_cost = new_td['cost']
        if self.rs.gold < new_cost:
            self._float('Not enough gold!', SIDEBAR_X + 80, GRID_Y + 20,
                        (220, 80, 80), 1.5)
            return True  # consumed the click but no merge; don't fall through to inspect

        anchor = (target.row, target.col)
        remove_tower_patches(target, self.ground_effects)
        del self.towers[anchor]
        compound = self._spawn_tower(anchor[0], anchor[1], compound_name)

        self.rs.gold -= new_cost
        self.rs.towers_built += 1
        self._float(f'-${new_cost}  {compound_name}!', compound.px,
                    compound.py - 20, (160, 220, 255), 1.6)
        return True

    # ── update ────────────────────────────────────────────────────────────────

    def _update(self, dt: float):
        sm = self.sidebar.speed_mult

        self.sidebar.tick(dt)

        # Track wave-clear transition for the reward state below.
        was_in_progress = self.wave_mgr.wave_in_progress

        # wave manager
        self.wave_mgr.update(dt, self.enemies, sm)

        # enemies
        for e in self.enemies:
            e.update(dt * sm, self.grid.haste_cells, self.grid.path_blocked())
            if e.reached_end:
                self.rs.lives -= e.lives_dmg
                # show the heart-loss at the enemy's exit point so multiple
                # simultaneous leaks don't pile onto the same screen pixel
                self._float(f'-{e.lives_dmg}♥', e.x, e.y - 12, C_DANGER, 1.4)
                if self.rs.lives <= 0:
                    self.rs.lives = 0
                    self._trigger_game_over()
                    return

        # towers + projectiles + ground effects all mint gold.
        gold_earned = 0
        for t in self.towers.values():
            gold_earned += t.update(dt, sm)
        for p in self.projs:
            gold_earned += p.update(dt * sm)
        for ge in self.ground_effects:
            ge.tick(dt, sm)
            gold_earned += ge.try_detonate(self.enemies)
        if gold_earned:
            self.rs.gold        += gold_earned
            self.rs.gold_earned += gold_earned

        # explosions
        for ex in self.explosions:
            ex.update(dt * sm)

        # purge dead — mutate in place so tower/projectile refs stay valid
        self.enemies[:]        = [e  for e  in self.enemies        if e.alive]
        self.projs[:]          = [p  for p  in self.projs          if p.alive]
        self.explosions[:]     = [ex for ex in self.explosions     if ex.alive]
        self.ground_effects[:] = [ge for ge in self.ground_effects if ge.alive]

        # float text
        self._floats = [(txt, x, y - 30*dt, timer - dt, col)
                        for txt, x, y, timer, col in self._floats
                        if timer - dt > 0]

        # Win / wave-reward / loss flow.
        # WaveManager flips wave_in_progress False when queue is empty AND no
        # alive enemies remain — same instant we want to award a reward or end.
        wave_just_cleared = (was_in_progress and not self.wave_mgr.wave_in_progress)

        if (self.wave_mgr.all_waves_done
                and not self.wave_mgr.wave_in_progress
                and len(self.enemies) == 0):
            if wave_just_cleared:
                self.rs.waves_cleared += 1
            self._trigger_win()
            return

        if wave_just_cleared:
            self.rs.waves_cleared += 1
            bonus = int(C.WAVE_CLEAR_BONUS)
            if bonus > 0:
                self.rs.gold        += bonus
                self.rs.gold_earned += bonus
                self._float(f'+${bonus} (wave clear)',
                            SIDEBAR_X + 80, GRID_Y + 20,
                            C_GOLD_COL, 1.6)
            # Draft fires only on scheduled waves AND when the pool has at
            # least one offerable element. Otherwise drop back to PLAYING.
            if (self.wave_mgr.wave_number in C.DRAFT_TRIGGER_WAVES
                    and self._undrafted_pool()):
                self._enter_state(STATE_DRAFT)
            return

        # update hover cell + validity
        mx, my = pygame.mouse.get_pos()
        self._hovered_cell = self.grid.pixel_to_grid(mx, my)
        if self._hovered_cell and self.sidebar.selected_type:
            self._placing_valid = self.grid.can_place(*self._hovered_cell)
        else:
            self._placing_valid = True

        # keep inspected tower reference alive
        if self.sidebar.inspected_tower:
            t = self.sidebar.inspected_tower
            if (t.row, t.col) not in self.towers:
                self.sidebar.deselect()

    # ── draw ─────────────────────────────────────────────────────────────────

    def _draw(self):
        self.screen.fill(C_BG)

        # Grid renders in every state — it's the map preview during MAP_REVEAL
        # and the playfield once we're playing.
        if self.state == STATE_PLAYING:
            hover = self._hovered_cell if self.sidebar.selected_type else None
            self.grid.draw(self.screen, hover, self._placing_valid)
        else:
            self.grid.draw(self.screen)

        # World entities only matter once a run is underway. Drawing them
        # under the DRAFT overlay keeps the board visible behind the cards.
        if self.state in (STATE_PLAYING, STATE_DRAFT, STATE_RUN_END):
            # Ground effects (Methane patches) draw under towers so the tower's
            # 2×2 footprint stays the dominant visual on its own tiles.
            for ge in self.ground_effects:
                ge.draw(self.screen)

            hov = self._hovered_cell
            for t in self.towers.values():
                sel = (self.sidebar.inspected_tower is t)
                hovered_on_tower = (
                    hov is not None
                    and t.row <= hov[0] < t.row + TOWER_TILES
                    and t.col <= hov[1] < t.col + TOWER_TILES
                )
                t.draw(self.screen, selected=sel,
                       show_range=sel or hovered_on_tower)

            for ex in self.explosions:
                ex.draw(self.screen)

            for e in sorted(self.enemies, key=lambda e: e.y):
                e.draw(self.screen, self.sidebar.speed_mult)

            for p in self.projs:
                p.draw(self.screen)

            font = pygame.font.SysFont(None, 20)
            for txt, x, y, timer, col in self._floats:
                alpha = min(255, int(255 * timer))
                t = font.render(txt, True, col)
                t.set_alpha(alpha)
                self.screen.blit(t, (int(x), int(y)))

        # Sidebar + top bar only when playing. Pre-game screens draw their own.
        if self.state == STATE_PLAYING:
            self.sidebar.update_and_draw(
                self.screen, self.rs.gold, self.rs.lives,
                self.wave_mgr.wave_number,
                self.wave_mgr.total_waves,
                self.wave_mgr.wave_in_progress,
                self.wave_mgr.can_start_wave(),
            )

        # Active screen overlay (map reveal / draft / wave reward / run end).
        if self._screen is not None:
            self._screen.draw(self.screen)

        # Dashboard on top of everything.
        self.dashboard.draw(self.screen)

        pygame.display.flip()

    # ── helpers ───────────────────────────────────────────────────────────────

    def _float(self, text: str, x: float, y: float, color,
               duration: float = 1.0):
        self._floats.append((text, x, y, duration, color))

    def _trigger_game_over(self):
        self._game_over = True
        self._finalize_run()
        self._enter_state(STATE_RUN_END)

    def _trigger_win(self):
        self._game_won = True
        self._finalize_run()
        self._enter_state(STATE_RUN_END)

    def _finalize_run(self):
        """Apply meta unlocks based on the just-ended run and persist."""
        self._new_unlocks = self.meta.evaluate_unlocks(self.rs)
        if self._new_unlocks:
            try:
                self.meta.save()
            except OSError:
                # disk write failed; the run's unlocks are still live in-memory
                # but won't survive a restart. Surface but don't crash.
                self._new_unlocks.append('(warning: could not save meta_state.json)')
