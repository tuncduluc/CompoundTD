"""
RunState — single source of truth for per-run state.

Anything that lives only as long as the current run lives here:
  - chosen map (data + name)
  - drafted blueprint roster (tower types the player can build this run)
  - gold, lives
  - stats counters for the run-end screen

Reset between runs. Distinct from meta state (variety unlocks) which persists
across runs in meta.py.
"""
import time
import constants as C   # live-read for STARTING_GOLD/STARTING_LIVES (invariant #2)


class RunState:
    def __init__(self):
        # current map for this run
        self.map_data: dict | None = None
        self.map_name: str | None  = None

        # drafted roster — list of tower-type strings (e.g. 'palm', 'tiki').
        # Build menu only shows these. Wave rewards append to this list.
        self.drafted_roster: list[str] = []

        # per-run resources
        self.gold:  int = C.STARTING_GOLD
        self.lives: int = C.STARTING_LIVES

        # run summary stats
        self.run_started_at: float = time.monotonic()
        self.towers_built: int     = 0
        self.gold_earned: int      = 0   # cumulative across the run
        self.waves_cleared: int    = 0

    # ── lifecycle ─────────────────────────────────────────────────────────────
    def start_new_run(self, map_data: dict):
        self.map_data       = map_data
        self.map_name       = map_data['name']
        # Step 2.5: run begins with STARTING_ELEMENT pre-loaded; drafts fire
        # only on DRAFT_TRIGGER_WAVES, not at run start.
        self.drafted_roster = [C.STARTING_ELEMENT]

        self.gold  = C.STARTING_GOLD
        self.lives = C.STARTING_LIVES

        self.run_started_at = time.monotonic()
        self.towers_built   = 0
        self.gold_earned    = 0
        self.waves_cleared  = 0

    # ── queries ───────────────────────────────────────────────────────────────
    def elapsed_seconds(self) -> float:
        return time.monotonic() - self.run_started_at

    def add_to_roster(self, ttype: str):
        """Append a blueprint to the buildable roster. Duplicates allowed —
        the locked design lets wave rewards offer repeats of existing kits."""
        self.drafted_roster.append(ttype)
