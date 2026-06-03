import numpy as np
import json
import sys
import os
import time
import argparse
from z3 import Solver, Bool, And, Or, Not, Implies, Sum, sat, unsat, If
from collections import deque

def parse_args():
    parser = argparse.ArgumentParser(description="Z3 Symmetry-Enforced Global SMT Solver")
    parser.add_argument("--run_id", type=str, required=True, help="Unique run ID")
    parser.add_argument("--n", type=int, required=True, help="Grid size n")
    parser.add_argument("--prev_json", type=str, default=None, help="Path to best JSON to start target_k from (optional)")
    parser.add_argument("--target_k", type=int, default=None, help="Desired live cell count (starting target)")
    parser.add_argument("--symmetry", type=str, default="diagonal", 
                        choices=["diagonal", "anti_diagonal", "rot180", "horizontal", "vertical", "none"],
                        help="Symmetry type to enforce")
    parser.add_argument("--timeout", type=int, default=60, help="Timeout in seconds per Z3 check (default 60s)")
    return parser.parse_args()

def load_grid_cells(json_path):
    if not json_path or not os.path.exists(json_path):
        return 0
    try:
        with open(json_path, 'r') as f:
            data = json.load(f)
        return int(data.get("claimed_cells", 0))
    except Exception as e:
        print(f"Error loading {json_path}: {e}")
        return 0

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
    else:
        # Also save symmetric solutions as symmetric-specific if they don't beat the global asymmetric record
        sym_sol_path = f"solutions/best_n{n}_symmetric_{run_id}.json"
        with open(sym_sol_path, 'w') as f:
            json.dump(solution, f, indent=2)
        print(f"Saved valid symmetric solution ({live_cells} cells) to {sym_sol_path}", flush=True)
        with open("candidate.json", 'w') as f:
            json.dump(solution, f, indent=2)
        return False

def add_symmetry_constraints(solver, x, n, symmetry_type):
    print(f"Enforcing {symmetry_type} symmetry constraints...", flush=True)
    count = 0
    if symmetry_type == "diagonal":
        for r in range(n):
            for c in range(r + 1, n):
                solver.add(x[r][c] == x[c][r])
                count += 1
    elif symmetry_type == "anti_diagonal":
        for r in range(n):
            for c in range(n):
                if r + c < n - 1:
                    solver.add(x[r][c] == x[n - 1 - c][n - 1 - r])
                    count += 1
    elif symmetry_type == "rot180":
        for r in range(n):
            for c in range(n):
                idx1 = r * n + c
                idx2 = (n - 1 - r) * n + (n - 1 - c)
                if idx1 < idx2:
                    solver.add(x[r][c] == x[n - 1 - r][n - 1 - c])
                    count += 1
    elif symmetry_type == "horizontal":
        for r in range(n // 2):
            for c in range(n):
                solver.add(x[r][c] == x[n - 1 - r][c])
                count += 1
    elif symmetry_type == "vertical":
        for r in range(n):
            for c in range(n // 2):
                solver.add(x[r][c] == x[r][n - 1 - c])
                count += 1
    print(f"Added {count} symmetry equivalence relations.", flush=True)

def main():
    args = parse_args()
    n = args.n
    n_padded = n + 2

    # Determine starting target count
    best_live = load_grid_cells(args.prev_json)
    if args.target_k is not None:
        target_k = args.target_k
    else:
        target_k = best_live + 1

    print(f"Starting Symmetry-Enforced Search for n={n}.", flush=True)
    print(f"Current record cell count: {best_live} cells.", flush=True)
    print(f"Target count: {target_k} cells.", flush=True)

    # Create Solver
    solver = Solver()
    if args.timeout:
        solver.set("timeout", args.timeout * 1000)

    # Variables
    x = [[Bool(f"x_{r}_{c}") for c in range(n)] for r in range(n)]

    # Add symmetry constraints
    if args.symmetry != "none":
        add_symmetry_constraints(solver, x, n, args.symmetry)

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
                # Exterior ring cells must not have exactly 3 live neighbors
                solver.add(nbr_sum != 3)

    lazy_steps = 0
    improved = False

    while True:
        # Update objective to current target_k
        # To avoid duplicating target_k constraints, we use a solver push/pop or just assert
        # Since target_k only strictly increases, we can just add a new constraint that pushes it up!
        solver.push()
        solver.add(Sum([If(x[r][c], 1, 0) for r in range(n) for c in range(n)]) >= target_k)

        print(f"\nSearching for a valid symmetric layout with k >= {target_k}...", flush=True)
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
                print(f"  Candidate is CONNECTED! Yielded {sol_live} cells.", flush=True)
                improved = True
                save_solution(grid_sol, sol_live, n, args.run_id, f"Symmetric-{args.symmetry}")
                target_k = sol_live + 1
                solver.pop()  # Pop the old target count constraint to add the strictly higher target count in the next loop
                continue
            else:
                # Disconnected! Add lazy cuts to the solver (which persist outside the pop)
                # But wait, to make cuts persistent across target_k increases, we add them at the base level!
                solver.pop()  # Pop the target constraint first so we can add cuts to the base level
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
                print(f"  UNSAT: No symmetric layout exists with k >= {target_k} ({elapsed:.2f}s)", flush=True)
            else:
                print(f"  Timeout/Unknown: ({elapsed:.2f}s)", flush=True)
            break

    if improved:
        print(f"\nSymmetric search complete. Found improved connected symmetric layouts!", flush=True)
    else:
        print(f"\nSymmetric search complete. No improvements found.", flush=True)

if __name__ == "__main__":
    main()
