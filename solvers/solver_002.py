import numpy as np
import json
import sys
import os
import time
import argparse
from z3 import Solver, Bool, And, Or, Not, Implies, Sum, sat, unsat
from collections import deque

def parse_args():
    parser = argparse.ArgumentParser(description="Z3 Exact Solver for Connected Maximum-Density Still Life")
    parser.add_argument("--run_id", type=str, default="002", help="Unique run ID")
    parser.add_argument("--n", type=int, default=17, help="Grid size n")
    parser.add_argument("--target_cells", type=int, default=None, help="Target number of cells to search for (if set, solves as SAT)")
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

def main():
    args = parse_args()
    n = args.n
    n_padded = n + 2  # Padded grid represents indices r in [-1, n], c in [-1, n]

    # Create solver
    solver = Solver()
    if args.timeout:
        solver.set("timeout", args.timeout * 1000)

    # 1. Variables
    # x[r][c] for interior grid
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
            # We only check cells that can have neighbors in the interior grid
            # (which is all cells in x_padded except the corner-most cells at distance 2)
            nbrs_indices = get_neighbors_indices(r, c, n_padded)
            nbrs_vars = [x_padded[nr][nc] for nr, nc in nbrs_indices]
            
            # Since nbrs_vars can contain False constants, Sum handles them fine
            nbr_sum = Sum([If(v, 1, 0) for v in nbrs_vars] if not isinstance(nbrs_vars[0], bool) else nbrs_vars)
            
            # If the cell is alive (can only happen if it's interior)
            if r > 0 and r < n_padded - 1 and c > 0 and c < n_padded - 1:
                cell_var = x_padded[r][c]
                # Survival: alive cell has 2 or 3 neighbors
                solver.add(Implies(cell_var, Or(nbr_sum == 2, nbr_sum == 3)))
                # No birth: dead cell does not have exactly 3 neighbors
                solver.add(Implies(Not(cell_var), nbr_sum != 3))
            else:
                # Exterior cell (always dead): no birth
                # nbr_sum cannot be 3
                solver.add(nbr_sum != 3)

    # Helper function to find a solution with at least `k` live cells
    # We can perform a binary search or linear search on the number of live cells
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
                print(f"  [k={k}] SAT check found grid with {live_cells} live cells (lazy step {lazy_steps}, {elapsed:.2f}s)")
                
                if connected:
                    solver.pop()
                    return grid_sol, live_cells
                else:
                    # Disconnected! Add lazy cut constraints
                    # For each component, its 8-neighborhood boundary must contain at least one live cell
                    # to connect it to the rest of the grid.
                    added_cuts = 0
                    for comp in components:
                        # Find 8-adjacent dead cells of this component
                        comp_set = set(comp)
                        boundary = set()
                        for cr, cc in comp:
                            for dr in [-1, 0, 1]:
                                for dc in [-1, 0, 1]:
                                    nr, nc = cr + dr, cc + dc
                                    if 0 <= nr < n and 0 <= nc < n and (nr, nc) not in comp_set:
                                        boundary.add((nr, nc))
                        
                        if boundary:
                            # Implies(Or(comp), Or(boundary))
                            comp_expr = Or([x[cr][cc] for cr, cc in comp])
                            boundary_expr = Or([x[br][bc] for br, bc in boundary])
                            solver.add(Implies(comp_expr, boundary_expr))
                            added_cuts += 1
                    
                    lazy_steps += 1
                    print(f"    Added {added_cuts} connectivity cut constraints.")
                    if lazy_steps > 500:
                        print("    Too many lazy steps. Breaking.")
                        solver.pop()
                        return None, 0
            else:
                print(f"  [k={k}] UNSAT ({elapsed:.2f}s)")
                solver.pop()
                return None, 0

    # Execute search
    if args.target_cells is not None:
        grid_sol, live_cells = solve_for_k(args.target_cells)
        if grid_sol:
            print(f"Success! Found connected still life with {live_cells} cells.")
            # Save
            save_solution(grid_sol, live_cells, n, args.run_id)
        else:
            print(f"Failed to find connected still life with >= {args.target_cells} cells.")
    else:
        # Optimize by incrementing k starting from a reasonable lower bound (e.g. n*n // 4)
        print("Starting optimization search...")
        best_grid = None
        best_live = 0
        
        # We can warm start if an existing best solution exists
        sol_path = f"solutions/best_n{n}.json"
        start_k = n * n // 4
        if os.path.exists(sol_path):
            try:
                with open(sol_path, 'r') as f:
                    old_data = json.load(f)
                best_live = old_data.get("claimed_cells", 0)
                best_grid = old_data.get("grid")
                print(f"Warm starting search from existing best of {best_live} cells.")
                start_k = best_live + 1
            except:
                pass

        k = start_k
        while True:
            print(f"Searching for solution with >= {k} live cells...")
            grid_sol, live_cells = solve_for_k(k)
            if grid_sol:
                best_grid = grid_sol
                best_live = live_cells
                save_solution(grid_sol, live_cells, n, args.run_id)
                k = best_live + 1
            else:
                break
        
        print(f"Optimization finished. Best solution found: {best_live} cells.")

def save_solution(grid, live_cells, n, run_id):
    solution = {
        "n": n,
        "claimed_cells": int(live_cells),
        "run_id": run_id,
        "method": "C-Z3-lazy",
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
        print(f"SAVED NEW GLOBAL BEST to {sol_path}")
        
    with open("candidate.json", 'w') as f:
        json.dump(solution, f, indent=2)

def If(cond, t, f):
    # Z3 helper
    from z3 import Implies, And, Or
    return cond

if __name__ == "__main__":
    # Custom If helper for Sum in Z3:
    # Instead of custom If, we can use z3.If
    from z3 import If
    main()
