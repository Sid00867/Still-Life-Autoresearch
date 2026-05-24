import numpy as np
import json
import sys
import os
import time
import argparse
import random
from collections import deque

def parse_args():
    parser = argparse.ArgumentParser(description="Z3-Free Greedy 3x3 Window Sweep Optimizer for Connected Still Life")
    parser.add_argument("--run_id", type=str, required=True, help="Unique run ID")
    parser.add_argument("--n", type=int, required=True, help="Grid size n")
    parser.add_argument("--prev_json", type=str, required=True, help="Path to best JSON to start VLNS from")
    parser.add_argument("--max_sweeps", type=int, default=10, help="Max full grid sweeps")
    return parser.parse_args()

def load_grid(json_path):
    with open(json_path, 'r') as f:
        data = json.load(f)
    grid = np.array(data["grid"], dtype=int)
    return grid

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

def check_stability_double_ring(padded_grid, r, c, n_padded):
    # Check cells within Chebyshev distance 2 of (r+1, c+1)
    ar_min = max(0, r + 1 - 2)
    ar_max = min(n_padded - 1, r + 1 + 2)
    ac_min = max(0, c + 1 - 2)
    ac_max = min(n_padded - 1, c + 1 + 2)
    
    for ar in range(ar_min, ar_max + 1):
        for ac in range(ac_min, ac_max + 1):
            # Count live neighbors
            nbrs = 0
            for dr in [-1, 0, 1]:
                for dc in [-1, 0, 1]:
                    if dr == 0 and dc == 0:
                        continue
                    nr, nc = ar + dr, ac + dc
                    if 0 <= nr < n_padded and 0 <= nc < n_padded:
                        if padded_grid[nr][nc] == 1:
                            nbrs += 1
            
            # Check stability rules
            if 1 <= ar < n_padded - 1 and 1 <= ac < n_padded - 1:
                cell_live = padded_grid[ar][ac]
                if cell_live == 1:
                    if nbrs < 2 or nbrs > 3:
                        return False
                else:
                    if nbrs == 3:
                        return False
            else:
                # Exterior ring cell: always dead, no birth
                if nbrs == 3:
                    return False
    return True

def main():
    args = parse_args()
    n = args.n
    n_padded = n + 2

    current_grid = load_grid(args.prev_json)
    best_live = int(np.sum(current_grid))
    print(f"Loaded warm start grid from {args.prev_json} with {best_live} cells.", flush=True)

    sweep_count = 0
    improved = False
    
    while sweep_count < args.max_sweeps:
        sweep_count += 1
        print(f"\n--- Starting Grid Sweep {sweep_count}/{args.max_sweeps} ---", flush=True)
        
        sweep_improved = False
        
        # Shuffle grid coordinates to introduce randomized exploration order
        coords = [(r, c) for r in range(n) for c in range(n)]
        random.shuffle(coords)
        
        for idx, (r, c) in enumerate(coords):
            # Define 3x3 window centered at (r, c)
            r_min = max(0, r - 1)
            r_max = min(n - 1, r + 1)
            c_min = max(0, c - 1)
            c_max = min(n - 1, c + 1)
            
            window_coords = [(x, y) for x in range(r_min, r_max + 1) for y in range(c_min, c_max + 1)]
            V = len(window_coords)
            
            # Count current live cells in the window
            curr_live = sum(current_grid[x][y] for x, y in window_coords)
            
            # Try all 2^V assignments
            for a in range(2**V):
                vals = [(a >> i) & 1 for i in range(V)]
                assigned_live = sum(vals)
                
                # We only search for configurations that strictly increase live cell count
                if assigned_live <= curr_live:
                    continue
                
                # Apply assignment to a temporary padded grid
                padded_grid = np.zeros((n_padded, n_padded), dtype=int)
                padded_grid[1:-1, 1:-1] = current_grid
                
                for idx_w, (x, y) in enumerate(window_coords):
                    padded_grid[x + 1][y + 1] = vals[idx_w]
                
                # 1. Verify stability in Chebyshev distance 2 neighborhood
                if check_stability_double_ring(padded_grid, r, c, n_padded):
                    # 2. Extract solution and check connectivity
                    grid_sol = padded_grid[1:-1, 1:-1]
                    connected, _ = verify_connectivity(grid_sol)
                    if connected:
                        # Success! We found a better valid connected configuration
                        sol_live = int(np.sum(grid_sol))
                        print(f"  Sweep {sweep_count} | Found improvement at ({r},{c})! Window live cells: {curr_live} -> {assigned_live}. Grid total: {best_live} -> {sol_live} cells.", flush=True)
                        current_grid = np.copy(grid_sol)
                        best_live = sol_live
                        sweep_improved = True
                        improved = True
                        save_solution(current_grid.tolist(), sol_live, n, args.run_id, f"Heuristic-G-3x3-Sweep-{sweep_count}")
                        break # Break the assignments loop for this coordinate
            
            if sweep_improved:
                # If we improved the grid, restart the sweep or continue with the new grid
                pass

        if not sweep_improved:
            print(f"Sweep {sweep_count} completed with no improvements found. Terminating optimization.", flush=True)
            break

    if improved:
        print(f"\nOptimization complete. Successfully improved grid density to {best_live} cells!", flush=True)
    else:
        print(f"\nOptimization complete. No improvements found.", flush=True)

if __name__ == "__main__":
    main()
