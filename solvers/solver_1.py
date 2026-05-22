import numpy as np
import json
import sys
import os
import time
import argparse
from scipy.ndimage import label

def parse_args():
    parser = argparse.ArgumentParser(description="Simulated Annealing for Connected Maximum-Density Still Life")
    parser.add_argument("--run_id", type=str, default="001", help="Unique run ID")
    parser.add_argument("--n", type=int, default=17, help="Grid size n")
    parser.add_argument("--steps", type=int, default=500000, help="Number of SA steps")
    parser.add_argument("--temp", type=float, default=5.0, help="Initial temperature")
    parser.add_argument("--alpha", type=float, default=1.0, help="Weight for live cells (maximization)")
    parser.add_argument("--beta", type=float, default=80.0, help="Weight for stability violations")
    parser.add_argument("--gamma", type=float, default=80.0, help="Weight for connectivity violations")
    parser.add_argument("--init", type=str, default="random", choices=["random", "beehive", "zebra", "chess", "warm"], help="Initialization method")
    parser.add_argument("--warm_file", type=str, default=None, help="Path to best JSON to warm start from")
    parser.add_argument("--seed", type=int, default=None, help="Random seed")
    return parser.parse_args()

def init_grid(n, init_type, warm_file=None):
    if init_type == "warm" and warm_file and os.path.exists(warm_file):
        try:
            with open(warm_file, 'r') as f:
                data = json.load(f)
            grid = np.array(data["grid"], dtype=int)
            if grid.shape == (n, n):
                print(f"Warm starting from {warm_file}")
                return grid
            else:
                print(f"Warm file shape {grid.shape} does not match requested size {n}x{n}. Falling back to random.")
        except Exception as e:
            print(f"Error loading warm file: {e}. Falling back to random.")

    if init_type == "random":
        return np.random.choice([0, 1], size=(n, n), p=[0.75, 0.25])
    
    grid = np.zeros((n, n), dtype=int)
    if init_type == "chess":
        for r in range(n):
            for c in range(n):
                if (r + c) % 2 == 0:
                    grid[r][c] = 1
    elif init_type == "zebra":
        # Zebra stripes of thickness 2
        for r in range(n):
            for c in range(n):
                if (r + c) % 4 in [0, 1]:
                    grid[r][c] = 1
    elif init_type == "beehive":
        # Tile with beehives: 6-cell structures
        # A beehive fits in 2x4:
        #  0 1 1 0
        #  1 0 0 1
        for r in range(0, n-1, 3):
            for c in range(0, n-3, 5):
                grid[r, c+1] = grid[r, c+2] = 1
                grid[r+1, c] = grid[r+1, c+3] = 1
    return grid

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
    # check region sum has shape (n+2, n+2) representing r in [-1, n], c in [-1, n]
    check_region_sum = np.zeros((n+2, n+2), dtype=int)
    for dr in [-1, 0, 1]:
        for dc in [-1, 0, 1]:
            if dr == 0 and dc == 0:
                continue
            check_region_sum += padded[1+dr : n+3+dr, 1+dc : n+3+dc]

    # Survival: live cells in interior (padded index 2 to n+1)
    live_mask = (grid == 1)
    interior_nbrs = check_region_sum[1:n+1, 1:n+1]
    survival_violations = np.sum(live_mask & ((interior_nbrs < 2) | (interior_nbrs > 3)))

    # Birth: dead cells in region r in [-1, n], c in [-1, n] (padded index 1 to n+2)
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
            # Find largest component
            sizes = np.bincount(labeled_array.ravel())
            # index 0 is background (dead cells)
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
    grid = init_grid(n, args.init, args.warm_file)
    
    live_cells, stab_viols, conn_viols = evaluate(grid, n)
    # Energy: minimize this
    # E = - alpha * live_cells + beta * stab_viols + gamma * conn_viols
    current_energy = -args.alpha * live_cells + args.beta * stab_viols + args.gamma * conn_viols

    best_grid = grid.copy()
    best_live = live_cells if (stab_viols == 0 and conn_viols == 0) else 0
    best_energy = current_energy

    print(f"Initial: Live={live_cells}, Stability Violations={stab_viols}, Connectivity Violations={conn_viols}, Energy={current_energy:.2f}")

    T = args.temp
    decay = 0.99999  # very slow cooling
    
    # Track statistics
    accepted_moves = 0
    start_time = time.time()

    for step in range(1, args.steps + 1):
        # Cool temperature
        T = args.temp * (1.0 - step / args.steps)
        if T <= 0:
            T = 1e-8

        # Copy grid and apply a move
        new_grid = grid.copy()
        move_type = np.random.choice(["flip", "block", "move"], p=[0.70, 0.10, 0.20])
        
        if move_type == "flip":
            r, c = np.random.randint(0, n, size=2)
            new_grid[r, c] = 1 - new_grid[r, c]
        elif move_type == "block":
            r = np.random.randint(0, n - 1)
            c = np.random.randint(0, n - 1)
            new_grid[r:r+2, c:c+2] = np.random.choice([0, 1], size=(2, 2))
        elif move_type == "move":
            live_indices = np.argwhere(grid == 1)
            dead_indices = np.argwhere(grid == 0)
            if len(live_indices) > 0 and len(dead_indices) > 0:
                l_idx = live_indices[np.random.randint(len(live_indices))]
                d_idx = dead_indices[np.random.randint(len(dead_indices))]
                new_grid[l_idx[0], l_idx[1]] = 0
                new_grid[d_idx[0], d_idx[1]] = 1

        new_live, new_stab, new_conn = evaluate(new_grid, n)
        new_energy = -args.alpha * new_live + args.beta * new_stab + args.gamma * new_conn

        delta_e = new_energy - current_energy
        
        # Acceptance criterion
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

            # Update best valid solution
            if stab_viols == 0 and conn_viols == 0:
                if live_cells > best_live:
                    best_live = live_cells
                    best_grid = grid.copy()
                    best_energy = current_energy
                    print(f"Step {step}/{args.steps}: NEW BEST VALID! Live={best_live}, Energy={best_energy:.2f}")

        # Periodic logging
        if step % 50000 == 0:
            elapsed = time.time() - start_time
            print(f"Step {step:7d} | T={T:6.4f} | E={current_energy:6.1f} | Live={live_cells:3d} | Stab={stab_viols:3d} | Conn={conn_viols:3d} | BestValid={best_live:3d} | Acc={accepted_moves} | {elapsed:.1f}s")

    elapsed_total = time.time() - start_time
    print(f"Finished Run {args.run_id} in {elapsed_total:.1f}s. Best Valid Live Cells: {best_live}")

    # Output solution
    if best_live > 0:
        solution = {
            "n": n,
            "claimed_cells": int(best_live),
            "run_id": args.run_id,
            "method": f"A-SA-{args.init}",
            "grid": best_grid.tolist()
        }
        
        # Write to local file
        os.makedirs("solutions", exist_ok=True)
        sol_path = f"solutions/best_n{n}.json"
        
        # Check if we beat current best (if file exists)
        beat_best = True
        if os.path.exists(sol_path):
            try:
                with open(sol_path, 'r') as f:
                    old_data = json.load(f)
                if old_data.get("claimed_cells", 0) >= best_live:
                    beat_best = False
                    print(f"Beaten by existing best of {old_data.get('claimed_cells', 0)} cells.")
            except:
                pass
        
        if beat_best:
            with open(sol_path, 'w') as f:
                json.dump(solution, f, indent=2)
            print(f"SAVED NEW GLOBAL BEST to {sol_path}")
            
        # Write candidate.json for verifier check
        with open("candidate.json", 'w') as f:
            json.dump(solution, f, indent=2)
            
        sys.exit(0)
    else:
        print("No valid still life was found.")
        sys.exit(1)

if __name__ == "__main__":
    main()
