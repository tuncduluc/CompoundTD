from constants import WAVES, ENEMY_DATA, wave_hp_mult
from enemy import Enemy


class WaveManager:
    def __init__(self, grid_ref):
        self._grid      = grid_ref
        self.wave_index = 0          # next wave to send (0-based)
        self.total_waves = len(WAVES)

        self._queue: list  = []      # [(abs_time, enemy_type), ...]
        self._clock: float = 0.0     # time since wave start
        self._running      = False
        self._hp_mult: float = 1.0   # multiplier for this wave's enemy HP

        self.enemies_spawned = 0
        self.enemies_killed  = 0     # updated externally by Game

    # ── public ────────────────────────────────────────────────────────────────

    @property
    def wave_number(self) -> int:
        """1-based number of the wave currently in progress or last sent.
        Returns 0 before any wave has been sent (ready state)."""
        return self.wave_index

    @property
    def wave_in_progress(self) -> bool:
        return self._running

    @property
    def all_waves_done(self) -> bool:
        return self.wave_index >= self.total_waves

    def can_start_wave(self) -> bool:
        return not self._running and not self.all_waves_done

    def start_wave(self):
        if not self.can_start_wave():
            return
        wave_def  = WAVES[self.wave_index]
        self.wave_index += 1
        self._queue   = _build_queue(wave_def)
        self._clock   = 0.0
        self._running = True
        self._hp_mult = wave_hp_mult(self.wave_index)
        self.enemies_spawned = len(self._queue)
        self.enemies_killed  = 0

    def update(self, dt: float, enemies_list: list, speed_mult: float = 1.0):
        if not self._running:
            return

        self._clock += dt * speed_mult

        while self._queue and self._queue[0][0] <= self._clock:
            _, etype = self._queue.pop(0)
            e = Enemy(etype, list(self._grid.path), hp_mult=self._hp_mult)
            enemies_list.append(e)

        # wave ends when all enemies in this wave are spawned AND all dead/gone
        if not self._queue:
            wave_enemies_alive = sum(
                1 for e in enemies_list if e.alive
            )
            if wave_enemies_alive == 0:
                self._running = False


def _build_queue(wave_def: list) -> list:
    """Convert wave definition to sorted [(abs_time, type)] list."""
    queue = []
    t = 0.0
    for etype, count, gap in wave_def:
        for _ in range(count):
            queue.append((t, etype))
            t += gap
    queue.sort(key=lambda x: x[0])
    return queue
