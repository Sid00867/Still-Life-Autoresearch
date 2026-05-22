import numpy as np
import json
import sys
import os
import time
import argparse
from z3 import Solver, Bool, And, Or, Not, Implies, Sum, sat, unsat, If
from collections import deque

def parse_args():
    parser = argparse.ArgumentParser(description="Z3 Core-Frozen Boundary Optimizer for Connected MDSL")
    parser.add_argument("--run_id", type=str, default="010", help="Unique run ID")
    parser.add_argument("--n", type=int, default=31, help="Grid size n")
    parser.add_argument("--prev_json", type=str, required=True, help="Path to smaller best JSON to warm start from")
    parser.add_argument("--freeze_depth", type=int, default=0, help="Border of core to keep active (0 = freeze entire core)")
    parser.add_argument("--target_cells", type=int, default=None, help="Target number of cells to search for")
    parser.add_argument("--timeout", type=int, default=600, help="Timeout in seconds per Z3 check")
    return parser.parse_args()

def load_and_pad_core(n, prev_json, freeze_depth):
    with open(prev_json, 'r') as f:
        data = json.load(f)
    prev_grid = np.array(data["grid"], dtype=int)
    n_prev = len(prev_grid)
    
    if n_prev >= n:
        raise ValueError(f"Previous grid size {n_prev} must be smaller than target size {n}")
        
    # Place core in the center
    r_offset = (n - n_prev) // 2
    c_offset = (n - n_prev) // 2
    
    grid = np.zeros((n, n), dtype=int)
    grid[r_offset : r_offset + n_prev, c_offset : c_offset + n_prev] = prev_grid
    
    # Active mask: True for cells that are allowed to change
    # We freeze the core except a border of depth `freeze_depth` at its edges
    active_mask = np.ones((n, n), dtype=bool)
    
    # Core interior bounds to freeze
    if n_prev > 2 * freeze_depth:
        fr_start_r = r_offset + freeze_depth
        fr_end_r = r_offset + n_prev - freeze_depth
        fr_start_c = c_offset + freeze_depth
        fr_end_c = c_offset + n_prev - freeze_depth
        active_mask[fr_start_r : fr_end_r, fr_start_c : fr_end_c] = False
        
    return grid, active_mask, n_prev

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

    if len(visited) == live_cells:
        return True, [list(visited)]
    
    # Find all components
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

def main():
    args = parse_args()
    n = args.n
    n_padded = n + 2

    # Create solver
    solver = Solver()
    if args.timeout:
        solver.set("timeout", args.timeout * 1000)

    # 1. Load core and determine frozen mask
    grid, active_mask, n_prev = load_and_pad_core(n, args.prev_json, args.freeze_depth)
    num_active = np.sum(active_mask)
    num_frozen = n * n - num_active
    print(f"Loaded core from {args.prev_json} ({n_prev}x{n_prev}) placed in {n}x{n} grid.", flush=True)
    print(f"Active cells: {num_active}, Frozen cells: {num_frozen}", flush=True)

    # 2. Variables
    x = [[Bool(f"x_{r}_{c}") for c in range(n)] for r in range(n)]

    # Assert values for frozen cells
    for r in range(n):
        for c in range(n):
            if not active_mask[r][c]:
                val = bool(grid[r][c] == 1)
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

    # 3. Stability Constraints
    for r in range(n_padded):
        for c in range(n_padded):
            nbrs_indices = get_neighbors_indices(r, c, n_padded)
            nbrs_vars = [x_padded[nr][nc] for nr, nc in nbrs_indices]
            
            # Sum neighbors using robust conversion
            nbr_sum = Sum([If(v, 1, 0) if not isinstance(v, (bool, int)) else (1 if v else 0) for v in nbrs_vars])
            
            if r > 0 and r < n_padded - 1 and c > 0 and c < n_padded - 1:
                cell_var = x_padded[r][c]
                # Survival: alive cell has 2 or 3 neighbors
                solver.add(Implies(cell_var, Or(nbr_sum == 2, nbr_sum == 3)))
                # No birth: dead cell does not have exactly 3 neighbors
                solver.add(Implies(Not(cell_var), nbr_sum != 3))
            else:
                # Exterior cell: no birth
                solver.add(nbr_sum != 3)

    # Helper function to find a solution with at least `k` live cells
    def solve_for_k(k):
        solver.push()
        solver.add(Sum([If(x[r][c], 1, 0) for r in range(n) for c in range(n)]) >= k)
        
        lazy_steps = 0
        while True:
            start_t = time.time()
            res = solver.check()
            elapsed = time.time() - start_t
            
            if res == sat:
                m = solver.model()
                # Extract grid
                grid_sol = [[1 if m.evaluate(x[r][c]) else 0 for c in range(n)] for r in range(n)]
                
                # Verify connectivity
                connected, components = verify_connectivity(grid_sol)
                live_cells = sum(sum(row) for row in grid_sol)
                print(f"  [k={k}] SAT check found grid with {live_cells} live cells (lazy step {lazy_steps}, {elapsed:.2f}s)", flush=True)
                
                if connected:
                    solver.pop()
                    return grid_sol, live_cells
                else:
                    # Disconnected! Add lazy cut constraints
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
                    print(f"    Added {added_cuts} connectivity cut constraints.", flush=True)
                    if lazy_steps > 500:
                        print("    Too many lazy steps. Breaking.", flush=True)
                        solver.pop()
                        return None, 0
            else:
                print(f"  [k={k}] UNSAT ({elapsed:.2f}s)", flush=True)
                solver.pop()
                return None, 0

    # Execute search
    if args.target_cells is not None:
        grid_sol, live_cells = solve_for_k(args.target_cells)
        if grid_sol:
            print(f"Success! Found connected still life with {live_cells} cells.", flush=True)
            save_solution(grid_sol, live_cells, n, args.run_id, n_prev)
        else:
            print(f"Failed to find connected still life with >= {args.target_cells} cells.", flush=True)
    else:
        print("Starting optimization search...", flush=True)
        best_grid = None
        best_live = 0
        
        # Warm start using current best for n (if it exists)
        sol_path = f"solutions/best_n{n}.json"
        start_k = n * n // 4
        if os.path.exists(sol_path):
            try:
                with open(sol_path, 'r') as f:
                    old_data = json.load(f)
                best_live = old_data.get("claimed_cells", 0)
                best_grid = old_data.get("grid")
                print(f"Warm starting search from existing best of {best_live} cells.", flush=True)
                start_k = best_live + 1
            except:
                pass
        else:
            # Otherwise start from core live cells + 1
            core_live = sum(sum(row) for row in grid)
            start_k = int(core_live) + 1
            print(f"No existing best found. Starting from core_live + 1 = {start_k}.", flush=True)

        k = start_k
        while True:
            print(f"Searching for solution with >= {k} live cells...", flush=True)
            grid_sol, live_cells = solve_for_k(k)
            if grid_sol:
                best_grid = grid_sol
                best_live = live_cells
                save_solution(grid_sol, live_cells, n, args.run_id, n_prev)
                k = best_live + 1
            else:
                break
        
        print(f"Optimization finished. Best solution found: {best_live} cells.", flush=True)

def save_solution(grid, live_cells, n, run_id, n_prev):
    solution = {
        "n": n,
        "claimed_cells": int(live_cells),
        "run_id": run_id,
        "method": f"C-Z3-core_frozen-{n_prev}",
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
        print(f"SAVED NEW GLOBAL BEST to {sol_path}", flush=True)
        
    with open("candidate.json", 'w') as f:
        json.dump(solution, f, indent=2)

if __name__ == "__main__":
    main()
