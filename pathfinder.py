"""
8-directional A* + string-pulling smoothing.

The grid A* gives a stair-stepped diagonal path. The smoother walks through it
and collapses runs of waypoints into straight-line segments wherever the cells
between them are unobstructed (Bresenham line-of-sight). The final waypoint
list is a sequence of arbitrary-angle segments, so enemies can move in any
direction, not just the 8 cardinals.
"""
import heapq
import math
from constants import GRID_ROWS, GRID_COLS, START_POS, END_POS

_SQRT2 = math.sqrt(2)

# (dr, dc, step_cost). Cardinals first so ties favour clean orthogonals.
_NEIGHBORS = (
    (-1,  0, 1.0), (1,  0, 1.0), (0, -1, 1.0), (0,  1, 1.0),
    (-1, -1, _SQRT2), (-1, 1, _SQRT2), (1, -1, _SQRT2), (1, 1, _SQRT2),
)


def _octile(a, b) -> float:
    dr = abs(a[0] - b[0])
    dc = abs(a[1] - b[1])
    return (dr + dc) + (_SQRT2 - 2) * min(dr, dc)


def astar(blocked: set, start: tuple | None = None,
          end:   tuple | None = None) -> list | None:
    """Shortest path from start (default START_POS) to end (default END_POS),
    smoothed into minimal-waypoint straight-line segments."""
    if start is None: start = START_POS
    if end   is None: end   = END_POS

    open_heap = [(_octile(start, end), 0.0, start)]
    came_from: dict = {}
    g: dict = {start: 0.0}

    while open_heap:
        _, cost, cur = heapq.heappop(open_heap)

        if cur == end:
            # reconstruct
            path = [cur]
            while cur in came_from:
                cur = came_from[cur]
                path.append(cur)
            path.reverse()
            return _smooth(path, blocked)

        if cost > g.get(cur, float('inf')):
            continue

        r, c = cur
        for dr, dc, step in _NEIGHBORS:
            nr, nc = r + dr, c + dc
            if not (0 <= nr < GRID_ROWS and 0 <= nc < GRID_COLS):
                continue
            if (nr, nc) in blocked:
                continue
            # diagonal: forbid corner-cutting through wall corners
            if dr != 0 and dc != 0:
                if (r + dr, c) in blocked or (r, c + dc) in blocked:
                    continue

            nb = (nr, nc)
            ng = cost + step
            if ng < g.get(nb, float('inf')):
                g[nb] = ng
                came_from[nb] = cur
                heapq.heappush(open_heap, (ng + _octile(nb, end), ng, nb))

    return None


# ── path smoothing (string pulling) ──────────────────────────────────────────

def _smooth(path: list, blocked: set) -> list:
    """Collapse waypoints whenever line-of-sight is clear between non-adjacent
    nodes. Result is a sequence of straight-line segments at any angle."""
    if len(path) < 3:
        return path
    out = [path[0]]
    i = 0
    n = len(path)
    while i < n - 1:
        # furthest j we can reach from i directly
        j = n - 1
        while j > i + 1:
            if _line_of_sight(path[i], path[j], blocked):
                break
            j -= 1
        out.append(path[j])
        i = j
    return out


def _line_of_sight(a: tuple, b: tuple, blocked: set) -> bool:
    """Bresenham line walk from a to b. Returns False if any cell crossed
    is blocked, including diagonal corner-cut cells."""
    r0, c0 = a
    r1, c1 = b
    if (r0, c0) in blocked or (r1, c1) in blocked:
        return False

    dr = abs(r1 - r0)
    dc = abs(c1 - c0)
    sr = 1 if r0 < r1 else -1
    sc = 1 if c0 < c1 else -1
    err = dr - dc
    r, c = r0, c0

    while True:
        if r == r1 and c == c1:
            return True
        e2 = 2 * err
        move_r = e2 > -dc
        move_c = e2 <  dr
        if move_r and move_c:
            # diagonal step — also check both corner cells
            if (r + sr, c) in blocked or (r, c + sc) in blocked:
                return False
            err -= dc; err += dr
            r += sr;   c += sc
        elif move_r:
            err -= dc
            r += sr
        elif move_c:
            err += dr
            c += sc
        else:
            return True
        if (r, c) in blocked:
            return False
