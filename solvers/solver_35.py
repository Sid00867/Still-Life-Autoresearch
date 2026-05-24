import numpy as np
import json
import sys
import os
import time
import argparse
import random
from z3 import Solver, Bool, And, Or, Not, Implies, Sum, sat, unsat, If
from collections import deque

def parse_args():
    parser = argparse.ArgumentParser(description="Z3 Multi-Mask VLNS Optimizer for Connected MDSL")
    parser.add_argument("--run_id", type=str, default="27", help="Unique run ID")
    parser.add_argument("--n", type=int, default=31, help="Grid size n")
    parser.add_argument("--prev_json", type=str, required=True, help="Path to best JSON to start VLNS from")
    parser.add_argument("--window_size", type=int, default=12, help="Size of the active sliding window W")
    parser.add_argument("--mode", type=str, choices=["sliding", "ring", "random_blocks", "sectors"], default="random_blocks", help="VLNS mask mode")
    parser.add_argument("--ring_width", type=int, default=2, help="Width of concentric rings for ring mode")
    parser.add_argument("--timeout", type=int, default=60, help="Timeout in seconds per Z3 check")
    parser.add_argument("--max_iters", type=int, default=300, help="Max iterations of VLNS")
    parser.add_argument("--random_block_count", type=int, default=300, help="Number of random block masks to generate")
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
        # Also copy to candidate.json for standard verification compatibility
        with open("candidate.json", 'w') as f:
            json.dump(solution, f, indent=2)
        return True
    return False

def generate_sliding_masks(n, w):
    masks = []
    # Generate overlapping windows of size w x w
    step = max(1, w // 2)
    for r in range(0, n - w + 1, step):
        for c in range(0, n - w + 1, step):
            mask = np.zeros((n, n), dtype=bool)
            mask[r : r + w, c : c + w] = True
            masks.append((mask, f"sliding_r{r}_c{c}_w{w}"))
    return masks

def generate_ring_masks(n, ring_width=2):
    masks = []
    num_rings = (n + 1) // 2
    for r_idx in range(0, num_rings, ring_width):
        mask = np.zeros((n, n), dtype=bool)
        # Set mask to True for cells in the ring layer
        for r in range(n):
            for c in range(n):
                # Calculate Chebyshev distance to the boundary
                dist = min(r, c, n - 1 - r, n - 1 - c)
                if r_idx <= dist < r_idx + ring_width:
                    mask[r][c] = True
        if np.any(mask):
            masks.append((mask, f"ring_d{r_idx}_w{ring_width}"))
    return masks

def generate_random_block_masks(n, num_masks=300):
    masks = []
    # Generate random multi-block configurations
    for i in range(num_masks):
        mask = np.zeros((n, n), dtype=bool)
        # Select randomized block size and count
        cfg = random.choice([
            {"size": 10, "count": 2},
            {"size": 8, "count": 3},
            {"size": 6, "count": 4},
            {"size": 12, "count": 1},
            {"size": 14, "count": 1},
            {"size": 4, "count": 8}
        ])
        block_size = cfg["size"]
        num_blocks = cfg["count"]
        
        for _ in range(num_blocks):
            r = random.randint(0, n - block_size)
            c = random.randint(0, n - block_size)
            mask[r : r + block_size, c : c + block_size] = True
            
        if np.any(mask):
            masks.append((mask, f"rand_blk_{block_size}x{num_blocks}_{i}"))
    return masks

def generate_sector_masks(n):
    masks = []
    # 1. Four Quadrants with generous overlap
    half = n // 2
    overlap = 3
    
    # TL
    mask = np.zeros((n, n), dtype=bool)
    mask[0 : half + overlap, 0 : half + overlap] = True
    masks.append((mask, "quadrant_TL"))
    
    # TR
    mask = np.zeros((n, n), dtype=bool)
    mask[0 : half + overlap, half - overlap : n] = True
    masks.append((mask, "quadrant_TR"))
    
    # BL
    mask = np.zeros((n, n), dtype=bool)
    mask[half - overlap : n, 0 : half + overlap] = True
    masks.append((mask, "quadrant_BL"))
    
    # BR
    mask = np.zeros((n, n), dtype=bool)
    mask[half - overlap : n, half - overlap : n] = True
    masks.append((mask, "quadrant_BR"))
    
    # 2. Diagonal wedges (Top, Bottom, Left, Right)
    # Wedge 1: Top
    mask = np.zeros((n, n), dtype=bool)
    for r in range(n):
        for c in range(n):
            if r <= c and r <= n - 1 - r:
                mask[r][c] = True
    masks.append((mask, "wedge_Top"))
    
    # Wedge 2: Bottom
    mask = np.zeros((n, n), dtype=bool)
    for r in range(n):
        for c in range(n):
            if r >= c and r >= n - 1 - r:
                mask[r][c] = True
    masks.append((mask, "wedge_Bottom"))
    
    # Wedge 3: Left
    mask = np.zeros((n, n), dtype=bool)
    for r in range(n):
        for c in range(n):
            if c <= r and c <= n - 1 - c:
                mask[r][c] = True
    masks.append((mask, "wedge_Left"))
    
    # Wedge 4: Right
    mask = np.zeros((n, n), dtype=bool)
    for r in range(n):
        for c in range(n):
            if c >= r and c >= n - 1 - c:
                mask[r][c] = True
    masks.append((mask, "wedge_Right"))
    
    # 3. Horizontal and Vertical bands (with overlap)
    slice_w = n // 4
    for i in range(4):
        # Horizontal
        mask = np.zeros((n, n), dtype=bool)
        start_r = max(0, i * slice_w - overlap)
        end_r = min(n, (i + 1) * slice_w + overlap)
        mask[start_r:end_r, :] = True
        masks.append((mask, f"band_H_{i}"))
        
        # Vertical
        mask = np.zeros((n, n), dtype=bool)
        start_c = max(0, i * slice_w - overlap)
        end_c = min(n, (i + 1) * slice_w + overlap)
        mask[:, start_c:end_c] = True
        masks.append((mask, f"band_V_{i}"))

    return masks

def main():
    args = parse_args()
    n = args.n
    n_padded = n + 2

    # Load initial best grid
    current_grid = load_grid(args.prev_json)
    best_live = int(np.sum(current_grid))
    print(f"Loaded warm start grid from {args.prev_json} with {best_live} cells.", flush=True)

    # Generate active masks based on mode
    if args.mode == "sliding":
        masks = generate_sliding_masks(n, args.window_size)
    elif args.mode == "ring":
        masks = generate_ring_masks(n, ring_width=args.ring_width)
    elif args.mode == "sectors":
        masks = generate_sector_masks(n)
    else:
        masks = generate_random_block_masks(n, num_masks=args.random_block_count)

    # Shuffle masks so we get a randomized order of optimization
    random.shuffle(masks)

    print(f"Generated {len(masks)} active masks for mode {args.mode}.", flush=True)

    iter_count = 0
    improved = False
    last_improvement_iter = 0

    for mask, mask_name in masks:
        if iter_count >= args.max_iters:
            break
        
        # Enforce the 50-iteration plateau rule
        if iter_count - last_improvement_iter > 50:
            print(f"\n[Plateau Rule Triggered] Stopping search at iteration {iter_count} due to {iter_count - last_improvement_iter} iterations without improvement.", flush=True)
            break
            
        iter_count += 1

        active_vars = np.sum(mask)
        print(f"\n[Iteration {iter_count}/{args.max_iters}] Mask: {mask_name} (Active cells: {active_vars})", flush=True)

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
                    # Survival: alive cell has 2 or 3 neighbors
                    solver.add(Implies(cell_var, Or(nbr_sum == 2, nbr_sum == 3)))
                    # No birth: dead cell does not have exactly 3 neighbors
                    solver.add(Implies(Not(cell_var), nbr_sum != 3))
                else:
                    # Exterior cell: no birth
                    solver.add(nbr_sum != 3)

        # Objective: Strictly better than current global best
        target_k = best_live + 1
        solver.add(Sum([If(x[r][c], 1, 0) for r in range(n) for c in range(n)]) >= target_k)

        # Check and handle lazy cuts
        lazy_steps = 0
        success = False
        while True:
            start_t = time.time()
            res = solver.check()
            elapsed = time.time() - start_t

            if res == sat:
                m = solver.model()
                grid_sol = [[1 if m.evaluate(x[r][c]) else 0 for c in range(n)] for r in range(n)]
                connected, components = verify_connectivity(grid_sol)
                sol_live = sum(sum(row) for row in grid_sol)

                print(f"  [k={target_k}] Found candidate with {sol_live} cells (lazy step {lazy_steps}, {elapsed:.2f}s)", flush=True)

                if connected:
                    # We found a better valid connected solution!
                    current_grid = np.array(grid_sol)
                    best_live = sol_live
                    improved = True
                    last_improvement_iter = iter_count
                    save_solution(grid_sol, sol_live, n, args.run_id, f"D-VLNS-{args.mode}-{mask_name}")
                    success = True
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
                    print(f"    Added {added_cuts} connectivity cut constraints.", flush=True)
                    if lazy_steps > 80:
                        print("    Reached lazy step limit for this window. Moving on.", flush=True)
                        break
            else:
                print(f"  [k={target_k}] UNSAT or Timeout ({elapsed:.2f}s)", flush=True)
                break

    if improved:
        print(f"\nOptimization cycle complete. Successfully improved to {best_live} cells!", flush=True)
    else:
        print(f"\nOptimization cycle complete. No improvements found.", flush=True)

if __name__ == "__main__":
    main()
