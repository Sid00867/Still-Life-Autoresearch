import numpy as np
import json
import sys
import os
import time
import argparse
from z3 import Solver, Bool, And, Or, Not, Implies, Sum, sat, unsat, If
from collections import deque

def parse_args():
    parser = argparse.ArgumentParser(description="Z3 Symmetric Reflection & Local Repair Solver")
    parser.add_argument("--run_id", type=str, required=True, help="Unique run ID")
    parser.add_argument("--n", type=int, required=True, help="Grid size n")
    parser.add_argument("--prev_json", type=str, required=True, help="Path to best asymmetric JSON to symmetrize")
    parser.add_argument("--target_k", type=int, default=None, help="Desired starting cell count (optional)")
    parser.add_argument("--radius", type=int, default=2, help="Chebyshev radius of active repair mask around violating cells (default 2)")
    parser.add_argument("--timeout", type=int, default=60, help="Timeout in seconds per Z3 check (default 60s)")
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
    else:
        sym_sol_path = f"solutions/best_n{n}_symmetric_{run_id}.json"
        with open(sym_sol_path, 'w') as f:
            json.dump(solution, f, indent=2)
        print(f"Saved valid symmetric solution ({live_cells} cells) to {sym_sol_path}", flush=True)
        with open("candidate.json", 'w') as f:
            json.dump(solution, f, indent=2)
        return False

def find_violating_cells(grid):
    n = len(grid)
    violating = set()
    
    # 1. Check interior cells
    for r in range(n):
        for c in range(n):
            nbrs = count_live_neighbors(grid, r, c, n)
            if grid[r][c] == 1:
                if nbrs < 2 or nbrs > 3:
                    violating.add((r, c))
            else:
                if nbrs == 3:
                    violating.add((r, c))
                    
    # 2. Check exterior cells (padding at r=-1, row=n, col=-1, col=n)
    # Padded representation is checked
    for r in range(-1, n + 1):
        for c in range(-1, n + 1):
            is_interior = (0 <= r < n and 0 <= c < n)
            if is_interior and grid[r][c] == 1:
                continue
            # Count live neighbors
            count = 0
            for dr in [-1, 0, 1]:
                for dc in [-1, 0, 1]:
                    if dr == 0 and dc == 0:
                        continue
                    nr, nc = r + dr, c + dc
                    if 0 <= nr < n and 0 <= nc < n:
                        count += grid[nr][nc]
            if count == 3:
                # Violating boundary cell! 
                # Add its interior neighbors to the interior violating set
                for dr in [-1, 0, 1]:
                    for dc in [-1, 0, 1]:
                        if dr == 0 and dc == 0:
                            continue
                        nr, nc = r + dr, c + dc
                        if 0 <= nr < n and 0 <= nc < n and grid[nr][nc] == 1:
                            violating.add((nr, nc))
                            
    return violating

def build_symmetric_repair_mask(n, violating, radius=2):
    mask = np.zeros((n, n), dtype=bool)
    for vr, vc in violating:
        for r in range(max(0, vr - radius), min(n, vr + radius + 1)):
            for c in range(max(0, vc - radius), min(n, vc + radius + 1)):
                mask[r][c] = True
                mask[c][r] = True  # Ensure mask is symmetric!
    return mask

def main():
    args = parse_args()
    n = args.n
    n_padded = n + 2

    # Load and symmetrize grid (diagonal symmetry)
    raw_grid = load_grid(args.prev_json)
    best_live = int(np.sum(raw_grid))
    
    sym_grid = np.copy(raw_grid)
    for r in range(n):
        for c in range(r + 1, n):
            sym_grid[c][r] = sym_grid[r][c]
            
    sym_live = int(np.sum(sym_grid))
    print(f"Loaded warm start from {args.prev_json} ({best_live} cells).", flush=True)
    print(f"Symmetrized version has {sym_live} cells.", flush=True)

    # Find violating cells
    violating = find_violating_cells(sym_grid)
    print(f"Found {len(violating)} violating cell coordinates in symmetrized grid.", flush=True)

    # Build repair mask
    mask = build_symmetric_repair_mask(n, violating, args.radius)
    active_count = int(np.sum(mask))
    print(f"Generated symmetric repair mask with {active_count} active cells (out of {n*n}).", flush=True)

    # Determine starting target
    if args.target_k is not None:
        target_k = args.target_k
    else:
        # If symmetrized count is higher than best asymmetric record, let's target that!
        # If it is lower, let's start at a safe lower bound (e.g. sym_live - 10) to guarantee a success
        target_k = min(sym_live, best_live - 5)
        # But let's never go below 100
        target_k = max(100, target_k)

    print(f"Starting target count: {target_k} cells.", flush=True)

    # Create Solver
    solver = Solver()
    if args.timeout:
        solver.set("timeout", args.timeout * 1000)

    # Variables
    x = [[Bool(f"x_{r}_{c}") for c in range(n)] for r in range(n)]

    # Freeze non-mask cells
    for r in range(n):
        for c in range(n):
            if not mask[r][c]:
                val = bool(sym_grid[r][c] == 1)
                solver.add(x[r][c] == val)

    # Enforce diagonal symmetry constraints on all variables
    for r in range(n):
        for c in range(r + 1, n):
            solver.add(x[r][c] == x[c][r])

    # Padded grid representation
    x_padded = []
    for r in range(n_padded):
        row = []
        for c in range(n_padded):
            if r == 0 or r == n_padded - 1 or c == 0 or c == n_padded - 1:
                row.append(False)  # Exterior ring is always dead
            else:
                row.append(x[r-1][c-1])
        x_padded.append(row)

    # Game of Life stability constraints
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

    lazy_steps = 0
    improved = False

    while True:
        solver.push()
        solver.add(Sum([If(x[r][c], 1, 0) for r in range(n) for c in range(n)]) >= target_k)

        print(f"\nSearching for valid connected symmetric repair with k >= {target_k}...", flush=True)
        start_t = time.time()
        res = solver.check()
        elapsed = time.time() - start_t

        if res == sat:
            m = solver.model()
            grid_sol = [[1 if m.evaluate(x[r][c]) else 0 for c in range(n)] for r in range(n)]
            connected, components = verify_connectivity(grid_sol)
            sol_live = sum(sum(row) for row in grid_sol)

            print(f"  Found candidate with {sol_live} cells (lazy step {lazy_steps}, {elapsed:.2f}s)", flush=True)

            if connected:
                print(f"  CONNECTED symmetric solution found! Yielded {sol_live} cells.", flush=True)
                improved = True
                save_solution(grid_sol, sol_live, n, args.run_id, f"SymmetricRepair-diagonal")
                target_k = sol_live + 1
                solver.pop()
                continue
            else:
                # Add lazy connectivity cuts at the base level
                solver.pop()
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
                if lazy_steps > 200:
                    print("    Reached lazy step limit. Terminating.", flush=True)
                    break
        else:
            solver.pop()
            if res == unsat:
                print(f"  UNSAT: No symmetric repair exists with k >= {target_k} ({elapsed:.2f}s)", flush=True)
            else:
                print(f"  Timeout/Unknown: ({elapsed:.2f}s)", flush=True)
            break

    if improved:
        print(f"\nSymmetric repair complete. Successfully found valid connected symmetric layouts!", flush=True)
    else:
        print(f"\nSymmetric repair complete. No valid layouts found.", flush=True)

if __name__ == "__main__":
    main()
