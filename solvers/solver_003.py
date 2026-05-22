import numpy as np
import json
import sys
import os
import time
import argparse
from scipy.ndimage import label

def parse_args():
    parser = argparse.ArgumentParser(description="Hybrid Warm-Start & Boundary SA Solver for Connected MDSL")
    parser.add_argument("--run_id", type=str, default="003", help="Unique run ID")
    parser.add_argument("--n", type=int, default=31, help="Target grid size n")
    parser.add_argument("--prev_json", type=str, required=True, help="Path to smaller best JSON to warm start from")
    parser.add_argument("--steps", type=int, default=500000, help="Number of SA steps")
    parser.add_argument("--temp", type=float, default=3.0, help="Initial temperature")
    parser.add_argument("--alpha", type=float, default=1.0, help="Weight for live cells")
    parser.add_argument("--beta", type=float, default=80.0, help="Weight for stability violations")
    parser.add_argument("--gamma", type=float, default=80.0, help="Weight for connectivity violations")
    parser.add_argument("--freeze_depth", type=int, default=2, help="How deep inside the core to freeze cells (must be >= 1)")
    parser.add_argument("--seed", type=int, default=None, help="Random seed")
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

def evaluate(grid, n):
    padded = np.pad(grid, 2, mode='constant', constant_values=0)
    check_region_sum = np.zeros((n+2, n+2), dtype=int)
    for dr in [-1, 0, 1]:
        for dc in [-1, 0, 1]:
            if dr == 0 and dc == 0:
                continue
            check_region_sum += padded[1+dr : n+3+dr, 1+dc : n+3+dc]

    # Survival: live cells in interior
    live_mask = (grid == 1)
    interior_nbrs = check_region_sum[1:n+1, 1:n+1]
    survival_violations = np.sum(live_mask & ((interior_nbrs < 2) | (interior_nbrs > 3)))

    # Birth: dead cells in check region (r in [-1, n], c in [-1, n])
    check_padded_cells = padded[1:n+3, 1:n+3]
    dead_mask = (check_padded_cells == 0)
    birth_violations = np.sum(dead_mask & (check_region_sum == 3))

    stability_violations = survival_violations + birth_violations

    # Connectivity
    live_cells = np.sum(grid)
    if live_cells == 0:
        connectivity_violations = n * n
    else:
        structure = np.ones((3, 3), dtype=int)
        labeled_array, num_features = label(grid, structure=structure)
        if num_features <= 1:
            connectivity_violations = 0
        else:
            sizes = np.bincount(labeled_array.ravel())
            if len(sizes) > 1:
                largest_comp_size = np.max(sizes[1:])
                connectivity_violations = live_cells - largest_comp_size
            else:
                connectivity_violations = live_cells

    return int(live_cells), int(stability_violations), int(connectivity_violations)

def main():
    args = parse_args()
    if args.seed is not None:
        np.random.seed(args.seed)

    n = args.n
    grid, active_mask, n_prev = load_and_pad_core(n, args.prev_json, args.freeze_depth)
    
    live_cells, stab_viols, conn_viols = evaluate(grid, n)
    current_energy = -args.alpha * live_cells + args.beta * stab_viols + args.gamma * conn_viols

    best_grid = grid.copy()
    best_live = live_cells if (stab_viols == 0 and conn_viols == 0) else 0
    best_energy = current_energy

    num_active = np.sum(active_mask)
    print(f"Loaded {args.prev_json} ({n_prev}x{n_prev}). Target size: {n}x{n}.")
    print(f"Total cells: {n*n}, Active cells to search: {num_active}, Frozen cells: {n*n - num_active}")
    print(f"Initial State: Live={live_cells}, Stability Violations={stab_viols}, Connectivity Violations={conn_viols}, Energy={current_energy:.2f}")

    T = args.temp
    accepted_moves = 0
    start_time = time.time()

    # Pre-extract active indices
    active_indices = np.argwhere(active_mask)

    for step in range(1, args.steps + 1):
        T = args.temp * (1.0 - step / args.steps)
        if T <= 0:
            T = 1e-8

        new_grid = grid.copy()
        
        # Decide move type on active cells
        move_type = np.random.choice(["flip", "move"], p=[0.80, 0.20])
        
        if move_type == "flip":
            # Pick a random active cell and flip
            idx = active_indices[np.random.randint(len(active_indices))]
            new_grid[idx[0], idx[1]] = 1 - new_grid[idx[0], idx[1]]
        elif move_type == "move":
            # Pick an active live cell and move to an active dead cell
            active_live = np.argwhere((grid == 1) & active_mask)
            active_dead = np.argwhere((grid == 0) & active_mask)
            if len(active_live) > 0 and len(active_dead) > 0:
                l_idx = active_live[np.random.randint(len(active_live))]
                d_idx = active_dead[np.random.randint(len(active_dead))]
                new_grid[l_idx[0], l_idx[1]] = 0
                new_grid[d_idx[0], d_idx[1]] = 1

        new_live, new_stab, new_conn = evaluate(new_grid, n)
        new_energy = -args.alpha * new_live + args.beta * new_stab + args.gamma * new_conn

        delta_e = new_energy - current_energy
        
        accept = False
        if delta_e < 0:
            accept = True
        else:
            prob = np.exp(-delta_e / T)
            if np.random.rand() < prob:
                accept = True

        if accept:
            grid = new_grid
            current_energy = new_energy
            live_cells = new_live
            stab_viols = new_stab
            conn_viols = new_conn
            accepted_moves += 1

            if stab_viols == 0 and conn_viols == 0:
                if live_cells > best_live:
                    best_live = live_cells
                    best_grid = grid.copy()
                    best_energy = current_energy
                    print(f"Step {step}/{args.steps}: NEW BEST VALID! Live={best_live}, Energy={best_energy:.2f}")

        if step % 100000 == 0:
            elapsed = time.time() - start_time
            print(f"Step {step:7d} | T={T:6.4f} | E={current_energy:6.1f} | Live={live_cells:3d} | Stab={stab_viols:3d} | Conn={conn_viols:3d} | BestValid={best_live:3d} | Acc={accepted_moves} | {elapsed:.1f}s")

    elapsed_total = time.time() - start_time
    print(f"Finished Warm-Start Boundary Run in {elapsed_total:.1f}s. Best Valid Live Cells: {best_live}")

    if best_live > 0:
        solution = {
            "n": n,
            "claimed_cells": int(best_live),
            "run_id": args.run_id,
            "method": f"D-BoundarySA-warm-{n_prev}",
            "grid": best_grid.tolist()
        }
        
        os.makedirs("solutions", exist_ok=True)
        sol_path = f"solutions/best_n{n}.json"
        
        beat_best = True
        if os.path.exists(sol_path):
            try:
                with open(sol_path, 'r') as f:
                    old_data = json.load(f)
                if old_data.get("claimed_cells", 0) >= best_live:
                    beat_best = False
            except:
                pass
        
        if beat_best:
            with open(sol_path, 'w') as f:
                json.dump(solution, f, indent=2)
            print(f"SAVED NEW GLOBAL BEST to {sol_path}")
            
        with open("candidate.json", 'w') as f:
            json.dump(solution, f, indent=2)
            
        sys.exit(0)
    else:
        print("No valid still life was found.")
        sys.exit(1)

if __name__ == "__main__":
    main()
