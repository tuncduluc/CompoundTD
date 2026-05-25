WINDOW_WIDTH  = 1280
WINDOW_HEIGHT = 720

TILE_SIZE   = 16          # base tile size (enemies walk on a single tile)
GRID_COLS   = 60
GRID_ROWS   = 40
GRID_X      = 0
GRID_Y      = 60          # top-bar height
GRID_WIDTH  = GRID_COLS * TILE_SIZE   # 960
GRID_HEIGHT = GRID_ROWS * TILE_SIZE   # 640

TOWER_TILES = 2                              # towers are TOWER_TILES × TOWER_TILES
TOWER_PX    = TOWER_TILES * TILE_SIZE         # tower footprint in pixels (32)

SIDEBAR_X     = GRID_WIDTH            # 960
SIDEBAR_WIDTH = WINDOW_WIDTH - GRID_WIDTH  # 320

START_POS = (0, 0)
END_POS   = (GRID_ROWS - 1, GRID_COLS - 1)

FPS            = 60
STARTING_GOLD  = 150
STARTING_LIVES = 20

# Wave economy + scaling. The HP curve is piecewise: geometric early, then a
# gentler late multiplier from LATE_GAME_THRESHOLD onward — continuing 1.30
# through W20 would land base HP at ~146× (absurd). wave_hp_mult() below is
# the single swap point if the curve shape ever needs to change again.
WAVE_HP_MULT_EARLY    = 1.30   # applied W1..LATE_GAME_THRESHOLD
WAVE_HP_MULT_LATE     = 1.15   # applied past LATE_GAME_THRESHOLD
LATE_GAME_THRESHOLD   = 10
WAVE_CLEAR_BONUS      = 50


def wave_hp_mult(wave_number: int) -> float:
    """Per-enemy HP multiplier for `wave_number` (1-based). Piecewise:
    EARLY rate compounds through LATE_GAME_THRESHOLD, then LATE rate
    compounds from that anchor forward."""
    n = max(1, wave_number)
    if n <= LATE_GAME_THRESHOLD:
        return WAVE_HP_MULT_EARLY ** (n - 1)
    anchor = WAVE_HP_MULT_EARLY ** (LATE_GAME_THRESHOLD - 1)
    return anchor * (WAVE_HP_MULT_LATE ** (n - LATE_GAME_THRESHOLD))


# ── draft pacing (locked 2026-05-23, Step 2.5) ────────────────────────────────
# H pre-loaded at run start. Drafts fire only after these waves clear; all
# other wave-clears go straight back to PLAYING (kill gold + WAVE_CLEAR_BONUS
# still apply). Adding/removing entries here is the only edit needed to
# reshape the pacing.
STARTING_ELEMENT     = 'H'
DRAFT_TRIGGER_WAVES  = (2, 5, 8, 11, 14, 17)
DRAFT_OFFER_SIZE     = 3
DRAFT_PICK_SIZE      = 1
REROLLS_PER_DRAFT    = 1
REROLL_EXCLUDES_PREVIOUS = True   # rerolled slot cannot redraw the same element

# ── colours ───────────────────────────────────────────────────────────────────
C_BG          = (25, 42, 25)
C_GRASS       = (62, 112, 58)
C_GRASS2      = (54, 100, 50)
C_PATH        = (185, 158, 92)
C_PATH2       = (170, 143, 78)
C_TOWER_BASE  = (115, 95, 60)     # stone-foundation under a tower (lighter checker)
C_TOWER_BASE2 = (95, 78, 50)      # alternating checker
C_START_BG    = (20, 180, 70)
C_END_BG      = (190, 50, 50)
C_GRID_LINE   = (42, 78, 40)
C_SIDEBAR     = (20, 30, 50)
C_TOPBAR      = (15, 23, 38)
C_WHITE       = (238, 238, 238)
C_GOLD_COL    = (255, 208, 0)
C_LIVES_COL   = (255, 90, 80)
C_WAVE_COL    = (110, 205, 255)
C_BTN         = (38, 55, 85)
C_BTN_HOVER   = (55, 78, 118)
C_BTN_SEL     = (45, 100, 65)
C_BTN_DIS     = (28, 38, 55)
C_DANGER      = (200, 60, 60)
C_SUCCESS     = (60, 200, 90)
C_WARNING     = (220, 170, 40)
C_GREY        = (130, 130, 130)

# ── damage types & armor tags ─────────────────────────────────────────────────
# Inert is reserved (no enemy uses it yet; future U/noble-gas-style enemies).
# Adding a new damage type or armor tag = extend these tuples + the table.
DAMAGE_TYPES = ('Kinetic', 'Thermal', 'Chemical')
ARMOR_TAGS   = ('Light', 'Heavy', 'Swarm', 'Inert')

DAMAGE_TYPE_MULT = {
    'Kinetic':  {'Light': 1.5, 'Heavy': 0.7, 'Swarm': 1.0, 'Inert': 0.5},
    'Thermal':  {'Light': 1.0, 'Heavy': 0.8, 'Swarm': 1.5, 'Inert': 0.6},
    'Chemical': {'Light': 1.0, 'Heavy': 1.5, 'Swarm': 0.7, 'Inert': 0.4},
}

# ── tower definitions ─────────────────────────────────────────────────────────
# Elements (solos) live here. Each is a basic projectile tower: stat shape +
# damage type, no mechanics. Mechanics live in compounds (added in step 2.2+).
# 'kind' distinguishes 'element' from 'compound' for merge logic.
TOWER_DATA = {
    'H': {
        'name': 'H',      'cost': 20,
        'damage': 4,      'range': 3.0,
        'atk_rate': 4.0,  'proj_speed': 320,
        'damage_type': 'Chemical',
        'body_col': (200, 220, 255), 'acc_col': (140, 170, 220),
        'proj_col': (220, 235, 255),
        'desc': 'Hydrogen. Spam / swarm sweep.',
        'special': None,
        'kind': 'element',
    },
    'O': {
        'name': 'O',      'cost': 40,
        'damage': 14,     'range': 4.0,
        'atk_rate': 1.4,  'proj_speed': 260,
        'damage_type': 'Chemical',
        'body_col': (255, 200, 200), 'acc_col': (200, 140, 140),
        'proj_col': (255, 220, 210),
        'desc': 'Oxygen. Versatile mid.',
        'special': None,
        'kind': 'element',
    },
    'C': {
        'name': 'C',      'cost': 75,
        'damage': 50,     'range': 7.0,
        'atk_rate': 0.5,  'proj_speed': 420,
        'damage_type': 'Thermal',
        'body_col': (60, 60, 60),    'acc_col': (30, 30, 30),
        'proj_col': (220, 130, 50),
        'desc': 'Carbon. Long-range sniper.',
        'special': None,
        'kind': 'element',
    },
    'Na': {
        'name': 'Na',     'cost': 55,
        'damage': 25,     'range': 4.0,
        'atk_rate': 1.0,  'proj_speed': 240,
        'damage_type': 'Chemical',
        'body_col': (255, 240, 100), 'acc_col': (210, 190, 60),
        'proj_col': (255, 245, 160),
        'desc': 'Sodium. Reliable workhorse.',
        'special': None,
        'kind': 'element',
    },
    'Fe': {
        'name': 'Fe',     'cost': 60,
        'damage': 60,     'range': 2.5,
        'atk_rate': 0.5,  'proj_speed': 200,
        'damage_type': 'Kinetic',
        'body_col': (120, 110, 100), 'acc_col': (80, 70, 60),
        'proj_col': (170, 160, 150),
        'desc': 'Iron. Frontline bruiser.',
        'special': None,
        'kind': 'element',
    },
}

# Draft / build-menu order. Compounds are not draftable — they're only
# reachable via merges — so they don't go in here.
TOWER_ORDER = ['H', 'O', 'C', 'Na', 'Fe']


# ── compounds & merge recipes ─────────────────────────────────────────────────
# Adding a new merge = one entry in MERGE_RECIPES *and* one entry in
# COMPOUND_DATA below. The two must land together — a recipe with no data
# would crash on merge. Recipes are unordered pairs (frozenset).
MERGE_RECIPES = {
    frozenset(['H',  'O']):  'Water',
    frozenset(['Fe', 'O']):  'Rust',
    frozenset(['C',  'O']):  'Smoke',
    frozenset(['Fe', 'C']):  'Steel',
    frozenset(['H',  'Fe']): 'Iron Hydride',
    frozenset(['H',  'C']):  'Methane',
}

# Place-on recipes: an element placed *on* an existing tower triggers an
# action rather than a normal merge. (placed_ttype, target_ttype) -> action.
# The action name dispatches to a handler in game.py.
PLACE_ON_RECIPES = {
    ('Na', 'Water'): 'naoh_bomb',
}

# Terrain compounds — what stays behind when a chemistry interaction leaves
# permanent geometry instead of a new tower. Adding a new terrain compound =
# one entry here; grid.py renders + blocks automatically.
TERRAIN_COMPOUND_DATA = {
    'NaOH': {
        'name':             'NaOH',
        'symbol':           'OH',
        'blocks_pathing':   True,
        'blocks_placement': True,
        'color':            (220, 220, 190),
        'border':           (160, 160, 130),
    },
}

# NaOH bomb scalars (Na placed on Water). All tunable.
NAOH_BOMB_DAMAGE         = 200
NAOH_BOMB_RADIUS         = 4.0   # tiles
NAOH_BOMB_WATER_SCALING  = 0.5   # bonus per adjacent Water tower

# Ground-effect tiles — patches/zones placed by towers like Methane. Adding
# a new ground-effect kind = one entry here + a tower's data references it.
GROUND_EFFECTS_DATA = {
    'methane_patch': {
        'damage_type': 'Thermal',
        'damage':      40,
        'radius':      1.5,   # tiles, detonation AoE
        'cooldown':    6.0,   # seconds before patch regenerates
    },
}

# Compound tower behaviors. Fields:
#   damage / range / atk_rate / proj_speed : projectile stats (0 = no projectile)
#   auras                                  : list of aura specs, see _tick_auras
#   stack                                  : False = overlap takes higher value;
#                                            True  = each instance applies (Rust)
#   upgradeable                            : False = sell/inspect only, no upgrades
COMPOUND_DATA = {
    'Water': {
        'name': 'Water', 'symbol': 'H2O', 'cost': 60,
        'damage': 6,     'range': 4.0,
        'atk_rate': 1.0, 'proj_speed': 260,
        'damage_type': 'Chemical',
        'body_col': (90, 160, 230), 'acc_col': (50, 110, 180),
        'proj_col': (160, 210, 245),
        'desc': 'H+O. Low-DPS projectile + slow aura.',
        'auras': [
            {'kind': 'slow', 'radius': 2.0, 'speed_mult': 0.6, 'duration': 0.4},
        ],
        'stack': False,
        'upgradeable': False,
        'kind': 'compound',
    },
    'Rust': {
        'name': 'Rust',  'symbol': 'FeO', 'cost': 100,
        'damage': 0,     'range': 0.0,
        'atk_rate': 0.0, 'proj_speed': 0,
        'damage_type': 'Chemical',
        'body_col': (155, 80, 40),  'acc_col': (105, 50, 25),
        'proj_col': (155, 80, 40),
        'desc': 'Fe+O. Huge DoT aura; stacks; +50% vs Heavy.',
        'auras': [
            {'kind': 'damage', 'radius': 6.0,
             'damage_per_tick': 8, 'tick_interval': 0.5,
             'damage_type': 'Chemical',
             'armor_bonus': {'Heavy': 1.5}},
        ],
        'stack': True,
        'upgradeable': False,
        'kind': 'compound',
    },
    'Smoke': {
        'name': 'Smoke', 'symbol': 'CO',  'cost': 115,
        'damage': 0,     'range': 0.0,
        'atk_rate': 0.0, 'proj_speed': 0,
        'damage_type': 'Thermal',
        'body_col': (135, 135, 135), 'acc_col': (85, 85, 85),
        'proj_col': (135, 135, 135),
        'desc': 'C+O. Grounds flyers + Thermal DoT vs ground.',
        'auras': [
            {'kind': 'damage', 'radius': 5.0,
             'damage_per_tick': 4, 'tick_interval': 0.5,
             'damage_type': 'Thermal',
             'ground_only': True},
            {'kind': 'ground_flyer', 'radius': 5.0,
             'duration_per_tile': 1.0},
        ],
        'stack': False,
        'upgradeable': False,
        'kind': 'compound',
    },
    'Steel': {
        'name': 'Steel', 'symbol': 'FeC', 'cost': 135,
        'damage': 100,   'range': 5.0,
        'atk_rate': 0.4, 'proj_speed': 420,
        'damage_type': 'Kinetic',
        'body_col': (175, 180, 195), 'acc_col': (115, 120, 135),
        'proj_col': (225, 230, 240),
        'desc': 'Fe+C. Single-target. Ignores Heavy armor.',
        'ignore_armor': ['Heavy'],
        'auras': [],
        'stack': False,
        'upgradeable': False,
        'kind': 'compound',
    },
    'Iron Hydride': {
        'name': 'Iron Hydride', 'symbol': 'FeH', 'cost': 80,
        'damage': 60,    'range': 6.0,
        'atk_rate': 0.5, 'proj_speed': 560,
        'damage_type': 'Kinetic',
        'body_col': (165, 145, 190), 'acc_col': (115, 100, 140),
        'proj_col': (210, 190, 230),
        'desc': 'H+Fe. Line pierce. -25% damage per subsequent hit.',
        'pierce': True,
        'pierce_falloff': 0.75,
        'auras': [],
        'stack': False,
        'upgradeable': False,
        'kind': 'compound',
    },
    'Methane': {
        'name': 'Methane', 'symbol': 'CH4', 'cost': 95,
        'damage': 0,     'range': 0.0,
        'atk_rate': 0.0, 'proj_speed': 0,
        'damage_type': 'Thermal',
        'body_col': (170, 200, 130), 'acc_col': (115, 145, 80),
        'proj_col': (170, 200, 130),
        'desc': 'H+C. Gas patches detonate on ground enemies.',
        'auras': [],
        # 4 patches around the tower's 2×2 footprint, one per orthogonal side.
        # Asymmetric so player can read which side each patch occupies.
        'patches': {
            'kind':    'methane_patch',
            'offsets': [(-1, 0), (2, 1), (1, -1), (0, 2)],
        },
        'stack': False,
        'upgradeable': False,
        'kind': 'compound',
    },
}

# Single lookup for the Tower class. Element entries are not duplicated — this
# union just adds compound entries on top.
TOWER_DATA.update(COMPOUND_DATA)

# Backfill 'symbol' field on elements so draw code can use a single field name
# across elements and compounds. For elements, symbol == name.
for _e in TOWER_ORDER:
    TOWER_DATA[_e].setdefault('symbol', TOWER_DATA[_e]['name'])

# ── enemy definitions ─────────────────────────────────────────────────────────
# Base values per locked spec (2026-05-21). Wave 1 = 1.00× of these; later
# waves scale via wave_hp_mult(). Speed is in pixels/sec (legacy unit;
# spec'd in tiles/sec — conversion is ~16× since TILE_SIZE=16).
ENEMY_DATA = {
    'grunt': {
        'name': 'Grunt', 'hp': 50,  'speed': 32,
        'reward': 3, 'color': (225, 130, 60),
        'radius': 7,  'lives_dmg': 1, 'flying': False,
        'armor': 'Light',
    },
    'runner': {
        'name': 'Runner', 'hp': 30,  'speed': 56,
        'reward': 2, 'color': (220, 210, 50),
        'radius': 5,  'lives_dmg': 1, 'flying': False,
        'armor': 'Swarm',
    },
    'tank': {
        'name': 'Tank', 'hp': 200, 'speed': 19,
        'reward': 10, 'color': (145, 62, 62),
        'radius': 9,  'lives_dmg': 3, 'flying': False,
        'armor': 'Heavy',
    },
    'flyer': {
        'name': 'Flyer', 'hp': 60,  'speed': 48,
        'reward': 5, 'color': (120, 185, 255),
        'radius': 6,  'lives_dmg': 1, 'flying': True,
        'armor': 'Light',
    },
    'boss': {
        'name': 'BOSS', 'hp': 700, 'speed': 16,
        'reward': 50, 'color': (175, 55, 220),
        'radius': 12, 'lives_dmg': 10, 'flying': False,
        'armor': 'Heavy',
    },
}

# ── upgrade constants ─────────────────────────────────────────────────────────
# cost multipliers keyed by *target* level (L2 = 0.75× base, L3 = 1.5× base)
UPGRADE_COST_MULTS  = {2: 0.75, 3: 1.5}
UPGRADE_DMG_MULT    = 1.35
UPGRADE_RANGE_MULT  = 1.10
UPGRADE_RATE_MULT   = 1.20
MAX_LEVEL           = 3
SELL_RATIO          = 0.65

# ── wave definitions  (type, count, spawn_gap_secs) ───────────────────────────
# Compositions per locked spec (2026-05-21 W1–10, 2026-05-23 W11–20). Flyers
# introduce W4 → forces C+O Smoke by then. Boss cadence W5/10/13/15/17/19/20.
# Late waves test draft integration: density rises, armor wall at W14, mid-arc
# boss surge W15, alternating air/armor/boss pressure W16–19, climax W20.
WAVES = [
    [('grunt',  8, 0.7)],
    [('grunt',  8, 0.7),  ('runner',  6, 0.5)],
    [('grunt',  6, 0.7),  ('runner', 10, 0.45), ('tank',  2, 1.0)],
    [('runner', 8, 0.45), ('tank',    4, 0.9),  ('flyer', 4, 0.6)],
    [('runner', 6, 0.45), ('tank',    4, 0.9),  ('boss',  1, 3.0)],
    [('runner',12, 0.4),  ('tank',    6, 0.85), ('flyer', 4, 0.55)],
    [('runner', 6, 0.4),  ('tank',    8, 0.8),  ('flyer', 8, 0.5)],
    [('runner',10, 0.4),  ('tank',   10, 0.75), ('flyer', 8, 0.45)],
    [('runner', 8, 0.35), ('tank',   12, 0.7),  ('flyer',12, 0.4)],
    [('runner', 6, 0.35), ('tank',   10, 0.65), ('flyer', 8, 0.4),  ('boss', 1, 4.0)],
    [('runner',12, 0.35), ('tank',   10, 0.6),  ('flyer',10, 0.4)],
    [('runner',12, 0.32), ('tank',    8, 0.6),  ('flyer',14, 0.38)],
    [('runner', 8, 0.32), ('tank',    8, 0.55), ('flyer', 8, 0.38), ('boss', 1, 3.5)],
    [('runner',10, 0.3),  ('tank',   16, 0.55), ('flyer', 8, 0.4)],
    [('runner', 6, 0.3),  ('tank',    8, 0.55), ('flyer',12, 0.38), ('boss', 2, 4.0)],
    [('runner',14, 0.28), ('tank',   12, 0.5),  ('flyer',16, 0.34)],
    [('runner',12, 0.28), ('tank',   14, 0.5),  ('flyer',10, 0.36), ('boss', 1, 3.5)],
    [('runner',12, 0.26), ('tank',   18, 0.48), ('flyer',14, 0.34)],
    [('runner',14, 0.26), ('tank',   12, 0.5),  ('flyer',14, 0.34), ('boss', 2, 4.0)],
    [('runner',12, 0.24), ('tank',   16, 0.48), ('flyer',16, 0.32), ('boss', 3, 4.0)],
]
