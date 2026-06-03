import numpy as np
import json
import sys
import os
import time
import argparse
from z3 import Solver, Bool, And, Or, Not, Implies, Sum, sat, unsat, If
from collections import deque

def parse_args():
    parser = argparse.ArgumentParser(description="Z3-Powered Coordinate-wise Local Sweep Solver")
    parser.add_argument("--run_id", type=str, required=True, help="Unique run ID")
    parser.add_argument("--n", type=int, required=True, help="Grid size n")
    parser.add_argument("--prev_json", type=str, required=True, help="Path to best JSON to start from")
    parser.add_argument("--window_size", type=int, default=6, help="Window size W (e.g. 6 or 8)")
    parser.add_argument("--step", type=int, default=2, help="Step size for window offsets (e.g. 1 or 2)")
    parser.add_argument("--timeout", type=int, default=10, help="Timeout in seconds per Z3 check (default 10s)")
    return parser.parse_args()

def load_grid(json_path):
    with open(json_path, 'r') as f:
        data = json.load(f)
    grid = np.array(data["grid"], dtype=int)
    return grid

def get_neighbors_indices(r, c, n_padded):
    indices = []
    for dr in [-1, 0, 1]:
        for dc in [-1, 0, 1]:
            if dr == 0 and dc == 0:
                continue
            nr, nc = r + dr, c + dc
            if 0 <= nr < n_padded and 0 <= nc < n_padded:
                indices.append((nr, nc))
    return indices

def verify_connectivity(grid):
    n = len(grid)
    live_cells = sum(grid[r][c] for r in range(n) for c in range(n))
    if live_cells == 0:
        return False, []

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

    if len(visited) == live_cells:
        return True, [list(visited)]
    
    all_visited = set()
    components = []
    for r in range(n):
        for c in range(n):
            if grid[r][c] == 1 and (r, c) not in all_visited:
                comp = []
                q = deque([(r, c)])
                all_visited.add((r, c))
                while q:
                    curr_r, curr_c = q.popleft()
                    comp.append((curr_r, curr_c))
                    for dr in [-1, 0, 1]:
                        for dc in [-1, 0, 1]:
                            if dr == 0 and dc == 0:
                                continue
                            nr, nc = curr_r + dr, curr_c + dc
                            if 0 <= nr < n and 0 <= nc < n and (nr, nc) not in all_visited and grid[nr][nc] == 1:
                                all_visited.add((nr, nc))
                                q.append((nr, nc))
                components.append(comp)
    return False, components

def save_solution(grid, live_cells, n, run_id, method_desc):
    solution = {
        "n": n,
        "claimed_cells": int(live_cells),
        "run_id": run_id,
        "method": method_desc,
        "grid": grid
    }
    
    os.makedirs("solutions", exist_ok=True)
    sol_path = f"solutions/best_n{n}.json"
    
    beat_best = True
    if os.path.exists(sol_path):
        try:
            with open(sol_path, 'r') as f:
                old_data = json.load(f)
            if old_data.get("claimed_cells", 0) >= live_cells:
                beat_best = False
        except:
            pass

    if beat_best:
        with open(sol_path, 'w') as f:
            json.dump(solution, f, indent=2)
        print(f"*** SAVED NEW GLOBAL BEST to {sol_path} ({live_cells} cells) ***", flush=True)
        with open("candidate.json", 'w') as f:
            json.dump(solution, f, indent=2)
        return True
    return False

def main():
    args = parse_args()
    n = args.n
    n_padded = n + 2
    w = args.window_size
    step = args.step

    # Load initial best grid
    current_grid = load_grid(args.prev_json)
    best_live = int(np.sum(current_grid))
    print(f"Loaded warm start grid from {args.prev_json} with {best_live} cells.", flush=True)

    # Generate overlapping windows of size w x w with specified step size
    windows = []
    for r in range(0, n - w + 1, step):
        for c in range(0, n - w + 1, step):
            mask = np.zeros((n, n), dtype=bool)
            mask[r : r + w, c : c + w] = True
            windows.append((mask, r, c))
            
    # Include an extra boundary-focused set of windows just in case
    # e.g. edge-aligned bands of size w x n or n x w to optimize longer seams
    print(f"Generated {len(windows)} local sweep windows of size {w}x{w} (step={step}).", flush=True)

    improved_global = False
    sweep_count = 0

    while True:
        sweep_count += 1
        print(f"\n================ STARTING SWEEP CYCLE #{sweep_count} ================", flush=True)
        sweep_improved = False

        for idx, (mask, wr, wc) in enumerate(windows):
            # Create Solver
            solver = Solver()
            if args.timeout:
                solver.set("timeout", args.timeout * 1000)

            # Variables
            x = [[Bool(f"x_{r}_{c}") for c in range(n)] for r in range(n)]

            # Freeze inactive cells to current grid values
            for r in range(n):
                for c in range(n):
                    if not mask[r][c]:
                        val = bool(current_grid[r][c] == 1)
                        solver.add(x[r][c] == val)

            # Create padded representation
            x_padded = []
            for r in range(n_padded):
                row = []
                for c in range(n_padded):
                    if r == 0 or r == n_padded - 1 or c == 0 or c == n_padded - 1:
                        row.append(False)  # Exterior ring is always dead
                    else:
                        row.append(x[r-1][c-1])
                x_padded.append(row)

            # Stability constraints on all cells
            for r in range(n_padded):
                for c in range(n_padded):
                    nbrs_indices = get_neighbors_indices(r, c, n_padded)
                    nbrs_vars = [x_padded[nr][nc] for nr, nc in nbrs_indices]
                    nbr_sum = Sum([If(v, 1, 0) if not isinstance(v, (bool, int)) else (1 if v else 0) for v in nbrs_vars])

                    if r > 0 and r < n_padded - 1 and c > 0 and c < n_padded - 1:
                        cell_var = x_padded[r][c]
                        solver.add(Implies(cell_var, Or(nbr_sum == 2, nbr_sum == 3)))
                        solver.add(Implies(Not(cell_var), nbr_sum != 3))
                    else:
                        solver.add(nbr_sum != 3)

            # Objective: Strictly better than current best live count
            target_k = best_live + 1
            solver.add(Sum([If(x[r][c], 1, 0) for r in range(n) for c in range(n)]) >= target_k)

            # Check and handle lazy cuts
            lazy_steps = 0
            while True:
                start_t = time.time()
                res = solver.check()
                elapsed = time.time() - start_t

                if res == sat:
                    m = solver.model()
                    grid_sol = [[1 if m.evaluate(x[r][c]) else 0 for c in range(n)] for r in range(n)]
                    connected, components = verify_connectivity(grid_sol)
                    sol_live = sum(sum(row) for row in grid_sol)

                    if connected:
                        current_grid = np.array(grid_sol)
                        best_live = sol_live
                        sweep_improved = True
                        improved_global = True
                        save_solution(grid_sol, sol_live, n, args.run_id, f"D-LocalSweep-{w}x{w}-r{wr}_c{wc}")
                        print(f"  [Window {idx+1}/{len(windows)}] SUCCESS at ({wr},{wc}): Improved to {sol_live} cells! ({elapsed:.2f}s)", flush=True)
                        break
                    else:
                        # Add lazy connectivity cuts
                        added_cuts = 0
                        for comp in components:
                            comp_set = set(comp)
                            boundary = set()
                            for cr, cc in comp:
                                for dr in [-1, 0, 1]:
                                    for dc in [-1, 0, 1]:
                                        nr, nc = cr + dr, cc + dc
                                        if 0 <= nr < n and 0 <= nc < n and (nr, nc) not in comp_set:
                                            boundary.add((nr, nc))
                            
                            if boundary:
                                comp_expr = Or([x[cr][cc] for cr, cc in comp])
                                boundary_expr = Or([x[br][bc] for br, bc in boundary])
                                solver.add(Implies(comp_expr, boundary_expr))
                                added_cuts += 1
                        
                        lazy_steps += 1
                        if lazy_steps > 40:
                            break
                else:
                    # UNSAT or Timeout, move to next window
                    break

        if not sweep_improved:
            print(f"\nSweep Cycle #{sweep_count} converged with no improvements. Ending solver.", flush=True)
            break

    if improved_global:
        print(f"\nLocal Sweep completed. Successfully improved to {best_live} cells!", flush=True)
    else:
        print(f"\nLocal Sweep completed. No improvements found.", flush=True)

if __name__ == "__main__":
    main()
