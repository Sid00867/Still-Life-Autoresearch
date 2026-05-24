import numpy as np
import json
import sys
import os
import time
import argparse
from z3 import Solver, Bool, And, Or, Not, Implies, Sum, sat, unsat, If
from collections import deque

def parse_args():
    parser = argparse.ArgumentParser(description="Z3 Exact Rigorous Solver for Connected Still Life")
    parser.add_argument("--run_id", type=str, required=True, help="Unique run ID")
    parser.add_argument("--n", type=int, required=True, help="Grid size n")
    parser.add_argument("--target_cells", type=int, required=True, help="Target number of cells to search for")
    parser.add_argument("--timeout", type=int, default=1800, help="Timeout in seconds")
    return parser.parse_args()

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
    target_k = args.target_cells

    print(f"Starting rigorous exact search for n={n}, target >= {target_k} cells...", flush=True)

    # Create solver
    solver = Solver()
    if args.timeout:
        solver.set("timeout", args.timeout * 1000)

    # 1. Variables
    x = [[Bool(f"x_{r}_{c}") for c in range(n)] for r in range(n)]

    # x_padded maps index 0 to -1, 1 to 0, ..., n to n-1, n+1 to n
    x_padded = []
    for r in range(n_padded):
        row = []
        for c in range(n_padded):
            if r == 0 or r == n_padded - 1 or c == 0 or c == n_padded - 1:
                row.append(False)  # Exterior ring is always dead
            else:
                row.append(x[r-1][c-1])
        x_padded.append(row)

    # 2. Stability Constraints
    for r in range(n_padded):
        for c in range(n_padded):
            nbrs_indices = get_neighbors_indices(r, c, n_padded)
            nbrs_vars = [x_padded[nr][nc] for nr, nc in nbrs_indices]
            nbr_sum = Sum([If(v, 1, 0) for v in nbrs_vars])
            
            if r > 0 and r < n_padded - 1 and c > 0 and c < n_padded - 1:
                cell_var = x_padded[r][c]
                # Survival: alive cell has 2 or 3 neighbors
                solver.add(Implies(cell_var, Or(nbr_sum == 2, nbr_sum == 3)))
                # No birth: dead cell does not have exactly 3 neighbors
                solver.add(Implies(Not(cell_var), nbr_sum != 3))
            else:
                # Exterior cell (always dead): no birth
                solver.add(nbr_sum != 3)

    # 3. Cell Count Objective
    solver.add(Sum([If(x[r][c], 1, 0) for r in range(n) for c in range(n)]) >= target_k)
    
    lazy_steps = 0
    start_time = time.time()
    
    while True:
        elapsed_so_far = time.time() - start_time
        remaining_timeout = args.timeout - elapsed_so_far
        if remaining_timeout <= 0:
            print(f"Search timed out after {elapsed_so_far:.2f} seconds.", flush=True)
            break
            
        solver.set("timeout", int(remaining_timeout * 1000))
        
        print(f"Checking SAT for k >= {target_k} (lazy step {lazy_steps}, elapsed: {elapsed_so_far:.2f}s)...", flush=True)
        res = solver.check()
        elapsed = time.time() - start_time - elapsed_so_far
        
        if res == sat:
            m = solver.model()
            grid_sol = [[1 if m.evaluate(x[r][c]) else 0 for c in range(n)] for r in range(n)]
            connected, components = verify_connectivity(grid_sol)
            sol_live = sum(sum(row) for row in grid_sol)
            
            print(f"  [k={target_k}] Found candidate with {sol_live} cells (lazy step {lazy_steps}, check_time: {elapsed:.2f}s)", flush=True)
            
            if connected:
                print(f"SUCCESS! Found connected still life of size {n} with {sol_live} cells!", flush=True)
                save_solution(grid_sol, sol_live, n, args.run_id, "C-Z3-lazy-rigorous")
                break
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
                print(f"    Added {added_cuts} connectivity cuts. Retrying...", flush=True)
                if lazy_steps > 800:
                    print("    Too many lazy steps. Stopping.", flush=True)
                    break
        elif res == unsat:
            print(f"PROVED UNSAT: No connected still life with >= {target_k} cells exists for n={n}! (elapsed: {time.time() - start_time:.2f}s)", flush=True)
            break
        else:
            # Unknown / Timeout
            print(f"TIMEOUT / UNKNOWN at k >= {target_k} (elapsed: {time.time() - start_time:.2f}s)", flush=True)
            break

if __name__ == "__main__":
    main()
