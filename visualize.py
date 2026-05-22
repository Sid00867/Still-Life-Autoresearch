import json
import os
import glob
import argparse
import numpy as np
import matplotlib.pyplot as plt
from matplotlib.animation import FuncAnimation

# ============================================================
# Conway Game of Life Still-Life Visualizer
# ------------------------------------------------------------
# Assumes solution JSONs live in ./solutions
#
# Expected JSON formats supported:
#
# 1) {
#       "grid": [[0,1,0...], ...]
#    }
#
# 2) {
#       "board": [[0,1,0...], ...]
#    }
#
# 3) {
#       "cells": [[x,y], [x,y], ...],
#       "n": 32
#    }
#
# ============================================================


def load_solution(path):
    with open(path, "r") as f:
        data = json.load(f)

    if "grid" in data:
        grid = np.array(data["grid"], dtype=np.uint8)

    elif "board" in data:
        grid = np.array(data["board"], dtype=np.uint8)

    elif "cells" in data:
        n = data.get("n")
        if n is None:
            raise ValueError(f"{path}: 'cells' format requires 'n'")

        grid = np.zeros((n, n), dtype=np.uint8)

        for x, y in data["cells"]:
            grid[y][x] = 1

    else:
        raise ValueError(f"Unsupported JSON structure in {path}")

    return grid


def step(grid):
    """
    One Conway Game of Life step.
    Non-toroidal boundaries.
    """

    h, w = grid.shape
    new_grid = np.zeros_like(grid)

    for y in range(h):
        for x in range(w):

            neighbors = 0

            for dy in (-1, 0, 1):
                for dx in (-1, 0, 1):

                    if dx == 0 and dy == 0:
                        continue

                    ny = y + dy
                    nx = x + dx

                    if 0 <= ny < h and 0 <= nx < w:
                        neighbors += grid[ny][nx]

            if grid[y][x] == 1:
                if neighbors in (2, 3):
                    new_grid[y][x] = 1
            else:
                if neighbors == 3:
                    new_grid[y][x] = 1

    return new_grid


def is_still_life(grid):
    next_grid = step(grid)
    return np.array_equal(grid, next_grid)


def visualize(grid, title="Still Life"):
    fig, ax = plt.subplots()

    current = grid.copy()

    im = ax.imshow(current, cmap="binary")
    ax.set_title(title)

    still = is_still_life(current)

    status_text = ax.text(
        0.02,
        1.02,
        f"Still Life: {still}",
        transform=ax.transAxes,
        fontsize=12,
        color="green" if still else "red"
    )

    generation_text = ax.text(
        0.75,
        1.02,
        "Gen: 0",
        transform=ax.transAxes,
        fontsize=12
    )

    generation = [0]

    def update(_):
        nonlocal current

        current = step(current)
        generation[0] += 1

        im.set_array(current)

        generation_text.set_text(f"Gen: {generation[0]}")

        stable = is_still_life(current)

        status_text.set_text(f"Still Life: {stable}")
        status_text.set_color("green" if stable else "red")

        return [im]

    ani = FuncAnimation(
        fig,
        update,
        interval=500,
        blit=False,
        cache_frame_data=False
    )

    plt.show()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--file",
        type=str,
        default=None,
        help="Specific JSON file to visualize"
    )

    args = parser.parse_args()

    if args.file:
        files = [args.file]
    else:
        files = sorted(glob.glob("solutions/*.json"))

    if not files:
        print("No solution JSONs found.")
        return

    print("\nFound solution files:\n")

    for i, f in enumerate(files):
        print(f"[{i}] {f}")

    idx = input("\nSelect file index: ").strip()

    try:
        idx = int(idx)
    except:
        print("Invalid selection.")
        return

    if idx < 0 or idx >= len(files):
        print("Index out of range.")
        return

    path = files[idx]

    grid = load_solution(path)

    live_cells = int(grid.sum())
    density = live_cells / grid.size

    print("\n===================================")
    print(f"File:      {path}")
    print(f"Shape:     {grid.shape}")
    print(f"Live:      {live_cells}")
    print(f"Density:   {density:.4f}")
    print(f"StillLife: {is_still_life(grid)}")
    print("===================================\n")

    visualize(
        grid,
        title=os.path.basename(path)
    )


if __name__ == "__main__":
    main()