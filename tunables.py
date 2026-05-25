"""
Central registry of game values exposed to the in-game Dashboard.

ADDING NEW TUNABLES — edit `build_sections()` below. One line per knob.

    # Mutate a key inside a dict (most common):
    dict_tunable(TOWER_DATA['H'], 'damage',
                 label='Damage', vmin=1, vmax=500, step=1)

    # Mutate a module-level constant:
    const_tunable('STARTING_GOLD',
                  label='Starting Gold', vmin=0, vmax=5000, step=10)

    # Arbitrary getter/setter:
    Tunable('Wave Spawn Multiplier',
            getter=lambda: WAVES_MULT[0],
            setter=lambda v: WAVES_MULT.__setitem__(0, v),
            vmin=0.5, vmax=5, step=0.1, fmt='×{:.2f}')

Group related knobs by putting them in the same `sections[...]` list — the
section name becomes a header in the dashboard.

When a tunable changes, the dashboard fires `on_change` so the game can refresh
caches (e.g. recompute tower stats). New entities (enemies, projectiles) always
pick up the new values automatically because they read the dicts at creation.
"""
from dataclasses import dataclass
from typing import Callable

import constants
from constants import (
    TOWER_DATA, ENEMY_DATA, TOWER_ORDER,
    COMPOUND_DATA,
    DAMAGE_TYPES, ARMOR_TAGS, DAMAGE_TYPE_MULT,
    GROUND_EFFECTS_DATA,
)


@dataclass
class Tunable:
    label:  str
    getter: Callable[[], float]
    setter: Callable[[float], None]
    vmin:   float = 0.0
    vmax:   float = 100.0
    step:   float = 1.0
    fmt:    str   = '{:.0f}'
    default: float = 0.0  # captured in __post_init__

    def __post_init__(self):
        self.default = self.getter()

    def get(self) -> float:
        return self.getter()

    def set(self, v: float):
        v = max(self.vmin, min(self.vmax, v))
        # snap to step
        steps = round((v - self.vmin) / self.step) if self.step else 0
        v = self.vmin + steps * self.step
        # clean tiny float drift
        if float(self.step).is_integer():
            v = int(round(v))
        else:
            v = round(v, 4)
        self.setter(v)

    def reset(self):
        self.setter(self.default)

    def display(self) -> str:
        return self.fmt.format(self.get())


# ── helper factories ──────────────────────────────────────────────────────────

def dict_tunable(d: dict, key: str, **kw) -> Tunable:
    return Tunable(
        getter=lambda: d[key],
        setter=lambda v: d.__setitem__(key, v),
        **kw,
    )


def const_tunable(attr: str, **kw) -> Tunable:
    return Tunable(
        getter=lambda: getattr(constants, attr),
        setter=lambda v: setattr(constants, attr, v),
        **kw,
    )


def damage_mult_tunable(dtype: str, armor: str) -> Tunable:
    return Tunable(
        label=f'{dtype} vs {armor}',
        getter=lambda: DAMAGE_TYPE_MULT[dtype][armor],
        setter=lambda v: DAMAGE_TYPE_MULT[dtype].__setitem__(armor, v),
        vmin=0.0, vmax=3.0, step=0.05, fmt='×{:.2f}',
    )


# Aura specs are nested in COMPOUND_DATA[name]['auras'][i]; dict_tunable doesn't
# reach there, so wrap the inner dict directly.
def aura_tunable(aura: dict, key: str, label: str, **kw) -> Tunable:
    return Tunable(
        label=label,
        getter=lambda: aura[key],
        setter=lambda v: aura.__setitem__(key, v),
        **kw,
    )


# ── the sections (EDIT ME) ────────────────────────────────────────────────────

def build_sections() -> dict[str, list[Tunable]]:
    s: dict[str, list[Tunable]] = {}

    s['Global (apply on Reset)'] = [
        const_tunable('STARTING_GOLD',
                      label='Starting Gold',  vmin=0, vmax=5000, step=10),
        const_tunable('STARTING_LIVES',
                      label='Starting Lives', vmin=1, vmax=200,  step=1),
        const_tunable('WAVE_HP_MULT_EARLY',
                      label='HP Mult W1..thr',  vmin=1.0, vmax=2.5, step=0.05, fmt='×{:.2f}'),
        const_tunable('WAVE_HP_MULT_LATE',
                      label='HP Mult past thr', vmin=1.0, vmax=2.5, step=0.05, fmt='×{:.2f}'),
        const_tunable('LATE_GAME_THRESHOLD',
                      label='Late-game wave',   vmin=1,   vmax=40,  step=1),
        const_tunable('WAVE_CLEAR_BONUS',
                      label='Wave Clear Bonus', vmin=0,   vmax=500, step=5),
        const_tunable('REROLLS_PER_DRAFT',
                      label='Rerolls / Draft',  vmin=0,   vmax=5,   step=1),
    ]

    s['Damage Types'] = [
        damage_mult_tunable(dt, ar)
        for dt in DAMAGE_TYPES
        for ar in ARMOR_TAGS
    ]

    s['NaOH Bomb (Na on Water)'] = [
        const_tunable('NAOH_BOMB_DAMAGE',
                      label='Base Damage',          vmin=10,  vmax=2000, step=10),
        const_tunable('NAOH_BOMB_RADIUS',
                      label='Radius (tiles)',       vmin=1.0, vmax=10.0, step=0.5, fmt='{:.1f}'),
        const_tunable('NAOH_BOMB_WATER_SCALING',
                      label='Adj-Water Scaling',    vmin=0.0, vmax=2.0,  step=0.05, fmt='×{:.2f}'),
    ]

    for kind, spec in GROUND_EFFECTS_DATA.items():
        s[f'Ground Effect: {kind}'] = [
            dict_tunable(spec, 'damage',
                         label='Damage',         vmin=0,    vmax=500, step=1),
            dict_tunable(spec, 'radius',
                         label='Radius (tiles)', vmin=0.5,  vmax=10,  step=0.5, fmt='{:.1f}'),
            dict_tunable(spec, 'cooldown',
                         label='Cooldown (s)',   vmin=0.5,  vmax=30,  step=0.5, fmt='{:.1f}'),
        ]

    s['Upgrades & Selling'] = [
        const_tunable('UPGRADE_DMG_MULT',
                      label='Upgrade Damage Mult', vmin=1.0, vmax=3.0, step=0.05, fmt='×{:.2f}'),
        const_tunable('UPGRADE_RANGE_MULT',
                      label='Upgrade Range Mult',  vmin=1.0, vmax=2.0, step=0.05, fmt='×{:.2f}'),
        const_tunable('UPGRADE_RATE_MULT',
                      label='Upgrade Rate Mult',   vmin=1.0, vmax=3.0, step=0.05, fmt='×{:.2f}'),
        const_tunable('SELL_RATIO',
                      label='Sell Refund Ratio',   vmin=0.0, vmax=1.0, step=0.05, fmt='{:.0%}'),
    ]

    for ttype in TOWER_ORDER:
        td = TOWER_DATA[ttype]
        s[f'Element: {td["name"]}'] = [
            dict_tunable(td, 'cost',
                         label='Cost',              vmin=1,  vmax=2000, step=5),
            dict_tunable(td, 'damage',
                         label='Damage',            vmin=1,  vmax=500,  step=1),
            dict_tunable(td, 'range',
                         label='Range (tiles)',     vmin=1,  vmax=20,   step=0.5, fmt='{:.1f}'),
            dict_tunable(td, 'atk_rate',
                         label='Attack Rate (/s)',  vmin=0.1,vmax=5,    step=0.05,fmt='{:.2f}'),
            dict_tunable(td, 'proj_speed',
                         label='Projectile Speed',  vmin=50, vmax=1500, step=10),
        ]

    for cname, cd in COMPOUND_DATA.items():
        sec = [dict_tunable(cd, 'cost',
                            label='Cost',              vmin=1, vmax=4000, step=5)]
        if cd.get('atk_rate', 0) > 0:
            sec += [
                dict_tunable(cd, 'damage',
                             label='Damage',            vmin=0,   vmax=500,  step=1),
                dict_tunable(cd, 'range',
                             label='Range (tiles)',     vmin=0,   vmax=20,   step=0.5, fmt='{:.1f}'),
                dict_tunable(cd, 'atk_rate',
                             label='Attack Rate (/s)',  vmin=0.1, vmax=5,    step=0.05, fmt='{:.2f}'),
            ]
        if 'pierce_falloff' in cd:
            sec.append(dict_tunable(cd, 'pierce_falloff',
                       label='Pierce Falloff',      vmin=0.1, vmax=1.0, step=0.05, fmt='×{:.2f}'))
        for i, aura in enumerate(cd.get('auras', [])):
            tag = f'Aura {i+1} ({aura["kind"]})'
            sec.append(aura_tunable(aura, 'radius',
                       label=f'{tag} Radius',     vmin=0.5, vmax=15, step=0.5, fmt='{:.1f}'))
            if aura['kind'] == 'slow':
                sec += [
                    aura_tunable(aura, 'speed_mult',
                                 label=f'{tag} Speed Mult', vmin=0.05, vmax=1.0, step=0.05, fmt='×{:.2f}'),
                    aura_tunable(aura, 'duration',
                                 label=f'{tag} Refresh (s)', vmin=0.1, vmax=5, step=0.1, fmt='{:.1f}'),
                ]
            elif aura['kind'] == 'damage':
                sec += [
                    aura_tunable(aura, 'damage_per_tick',
                                 label=f'{tag} Dmg/Tick',    vmin=0,    vmax=200, step=1),
                    aura_tunable(aura, 'tick_interval',
                                 label=f'{tag} Tick (s)',    vmin=0.05, vmax=5,   step=0.05, fmt='{:.2f}'),
                ]
            elif aura['kind'] == 'ground_flyer':
                sec.append(aura_tunable(aura, 'duration_per_tile',
                           label=f'{tag} Ground/tile (s)', vmin=0.1, vmax=10, step=0.1, fmt='{:.1f}'))
        s[f'Compound: {cname}'] = sec

    for etype, ed in ENEMY_DATA.items():
        s[f'Enemy: {ed["name"]}'] = [
            dict_tunable(ed, 'hp',
                         label='HP',           vmin=1,  vmax=20000, step=10),
            dict_tunable(ed, 'speed',
                         label='Speed (px/s)', vmin=10, vmax=500,   step=5),
            dict_tunable(ed, 'reward',
                         label='Gold Reward',  vmin=1,  vmax=1000,  step=1),
            dict_tunable(ed, 'lives_dmg',
                         label='Lives Damage', vmin=1,  vmax=50,    step=1),
        ]

    return s
