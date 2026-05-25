"""
Meta state — variety unlocks persisted across runs.

LOCKED DESIGN RULE: meta progression = variety, not power.
  ✓ ALLOWED: new blueprints, maps, enemies, modifiers (= more choices)
  ✗ FORBIDDEN: +gold, +damage, +lives, +build-speed, any stat boost (= power)

If you're adding to this file and it looks like a stat boost, stop and flag
back to Tunç + Poe. See Projects/Tower Defence § Locked design rules.
"""
import json
import os
from constants import TOWER_ORDER
from maps import ALL_MAP_NAMES

META_PATH_DEFAULT = 'meta_state.json'


class MetaState:
    """In-memory unlock state. Source of truth for what's draftable / pickable.
    Reads & writes a JSON file; tolerates corruption (resets to defaults)."""

    def __init__(self, path: str = META_PATH_DEFAULT):
        self._path = path
        # Defaults: the 5 base elements + all 3 authored maps.
        self.unlocked_blueprints: set[str] = set(TOWER_ORDER)
        self.unlocked_maps:       set[str] = set(ALL_MAP_NAMES)

    # ── persistence ──────────────────────────────────────────────────────────
    def load(self) -> None:
        if not os.path.exists(self._path):
            return
        try:
            with open(self._path, 'r', encoding='utf-8') as f:
                d = json.load(f)
        except (json.JSONDecodeError, OSError):
            # corrupt file: keep defaults, will overwrite on next save
            return
        # union with defaults so removing items from data doesn't lock the game
        self.unlocked_blueprints |= set(d.get('blueprints', []))
        self.unlocked_maps       |= set(d.get('maps', []))

    def save(self) -> None:
        d = {
            'blueprints': sorted(self.unlocked_blueprints),
            'maps':       sorted(self.unlocked_maps),
        }
        with open(self._path, 'w', encoding='utf-8') as f:
            json.dump(d, f, indent=2)

    # ── unlock evaluation ────────────────────────────────────────────────────
    def evaluate_unlocks(self, run_state) -> list[str]:
        """Apply unlock rules against the just-ended run.

        Returns a list of human-readable unlock strings to surface on the
        run-end screen. Empty list = nothing new unlocked.

        Step-3 placeholder: rules for unlocking elements 6–14 (Cl, N, Al, Au,
        Mg, Cu, S, P, U) go here as those elements get specced.
        """
        return []
