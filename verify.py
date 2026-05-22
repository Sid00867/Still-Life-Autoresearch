#!/usr/bin/env python3
"""
Verifier for Connected Maximum-Density Still Life.
Checks: (1) grid shape, (2) stability (survival), (3) stability (no birth,
including the one-cell exterior ring), (4) 8-connectivity of all live cells.
Usage:
  python verify.py --grid candidate.json
  python verify.py --selftest
"""

import json
import sys
from collections import deque

def count_live_neighbors(grid, r, c, n):
    count = 0
    for dr in [-1, 0, 1]:
        for dc in [-1, 0, 1]:
            if dr == 0 and dc == 0:
                continue
            nr, nc = r + dr, c + dc
            if 0 <= nr < n and 0 <= nc < n:
                count += grid[nr][nc]
    return count

def verify(grid):
    # (1) Shape
    n = len(grid)
    for row in grid:
        if len(row) != n:
            return False, f"INVALID: grid is not {n}x{n}"
        for cell in row:
            if cell not in (0, 1):
                return False, "INVALID: cells must be 0 or 1"

    live_cells = sum(grid[r][c] for r in range(n) for c in range(n))
    if live_cells == 0:
        return False, "INVALID: no live cells"

    # (2) Stability — survival: every live cell needs 2 or 3 live neighbors
    for r in range(n):
        for c in range(n):
            if grid[r][c] == 1:
                nbrs = count_live_neighbors(grid, r, c, n)
                if nbrs < 2 or nbrs > 3:
                    return False, f"INVALID: live cell at ({r},{c}) has {nbrs} neighbors (needs 2 or 3)"

    # (3) Stability — no birth: no dead cell (including exterior ring) has exactly 3 live neighbors
    # Exterior ring: cells at row -1, row n, col -1, col n (always dead, but check neighbor counts)
    for r in range(-1, n + 1):
        for c in range(-1, n + 1):
            # Only check dead cells
            is_interior = (0 <= r < n and 0 <= c < n)
            if is_interior and grid[r][c] == 1:
                continue  # live cell, already checked above
            # Count live neighbors of this dead cell (only interior cells can be alive)
            count = 0
            for dr in [-1, 0, 1]:
                for dc in [-1, 0, 1]:
                    if dr == 0 and dc == 0:
                        continue
                    nr, nc = r + dr, c + dc
                    if 0 <= nr < n and 0 <= nc < n:
                        count += grid[nr][nc]
            if count == 3:
                return False, f"INVALID: dead cell at ({r},{c}) has exactly 3 live neighbors (would be born)"

    # (4) 8-connectivity: all live cells reachable from each other
    # Find first live cell
    start = None
    for r in range(n):
        for c in range(n):
            if grid[r][c] == 1:
                start = (r, c)
                break
        if start:
            break

    visited = set()
    queue = deque([start])
    visited.add(start)
    while queue:
        r, c = queue.popleft()
        for dr in [-1, 0, 1]:
            for dc in [-1, 0, 1]:
                if dr == 0 and dc == 0:
                    continue
                nr, nc = r + dr, c + dc
                if 0 <= nr < n and 0 <= nc < n and (nr, nc) not in visited and grid[nr][nc] == 1:
                    visited.add((nr, nc))
                    queue.append((nr, nc))

    if len(visited) != live_cells:
        return False, f"INVALID: live cells not 8-connected ({len(visited)} reachable, {live_cells} total)"

    return True, f"VALID: n={n}, live_cells={live_cells}, density={live_cells/n**2*100:.2f}%"


def selftest():
    # Known valid: 2x2 block (4 cells, each has exactly 3 neighbors, no exterior births)
    block = [[0,0,0,0],[0,1,1,0],[0,1,1,0],[0,0,0,0]]
    ok, msg = verify(block)
    assert ok, f"selftest block failed: {msg}"

    # Known invalid: single live cell (0 neighbors, dies)
    single = [[0,0,0],[0,1,0],[0,0,0]]
    ok, msg = verify(single)
    assert not ok, "selftest single should have failed"

    # Known invalid: disconnected (two separate 2x2 blocks far apart)
    n = 8
    disconnected = [[0]*n for _ in range(n)]
    disconnected[0][0] = disconnected[0][1] = disconnected[1][0] = disconnected[1][1] = 1
    disconnected[6][6] = disconnected[6][7] = disconnected[7][6] = disconnected[7][7] = 1
    ok, msg = verify(disconnected)
    assert not ok, f"selftest disconnected should have failed: {msg}"

    print("SELFTEST PASSED")


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        selftest()
    elif "--grid" in sys.argv:
        idx = sys.argv.index("--grid")
        path = sys.argv[idx + 1]
        with open(path) as f:
            data = json.load(f)
        grid = data["grid"]
        ok, msg = verify(grid)
        print(msg)
        # Also print claimed vs actual
        actual = sum(grid[r][c] for r in range(len(grid)) for c in range(len(grid)))
        if "claimed_cells" in data and data["claimed_cells"] != actual:
            print(f"WARNING: claimed_cells={data['claimed_cells']} but actual live cells={actual}")
        sys.exit(0 if ok else 1)
    else:
        print("Usage: python verify.py --grid <file.json> | --selftest")
        sys.exit(1)