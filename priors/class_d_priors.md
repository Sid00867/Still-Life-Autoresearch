# Priors for Connected Maximum-Density Still Life

This document outlines structural and mathematical priors extracted from Game of Life density literature and exact solver research (including Chu & Stuckey 2012). These priors are designed to guide the search algorithms (e.g. initialization, mutation operators, and constraint propagation).

## 1. High-Density Building Blocks & Tiling Patterns

- **2x2 Block**:
  - The absolute densest local configuration (4 live cells in a 2x2 bounding box).
  - Density: 100%.
  - Constraint: Requires an empty 1-cell border around it to prevent births/deaths, which drops its effective density when tiled.
  - Role: Extremely useful inside the core of the still life if surrounded by stable connectors.

- **Beehive (6 cells in 2x4)**:
  - Very stable and highly efficient block.
  - Density: 75%.
  - Commonly found in dense patterns and along boundary regions of optimal still lifes.

- **Loaf (7 cells in 3x4)**:
  - Efficient boundary behavior, often used to cap or round off the corners and edges of a dense grid.

- **Pond (8 cells in 4x4)**:
  - Stable interior piece.

- **Optimal Periodic Tilings**:
  - For large grids, the theoretical maximum density in the infinite plane is **1/2** (50%).
  - The standard periodic tilings that achieve 50% density are **Zebra Stripes** (alternating diagonal bands of thickness 2) and **Chicken Wire**.
  - **Period-54 Tiling**: Chu & Stuckey identified a specific period-54 tiling that minimizes wastage in standard (unconstrained) still lifes.

## 2. Wastage Minimization (Chu & Stuckey)

- Instead of directly maximizing live cells $N_{live}$, we minimize **wastage** $W$:
  $$W = \sum \text{forced dead cells}$$
- In any stable still life, live cells cannot be placed arbitrarily close to each other. For example:
  - Every 2x2 block of live cells forces its adjacent border of dead cells to remain dead.
  - Every dead cell with 3 live neighbors must be "repaired" by either killing one of its neighbors or adding another to prevent birth.
- The theoretical minimum wastage is concentrated:
  - In a **3-cell wide boundary band** along the edges of the $n \times n$ grid.
  - At the **4x4 corner regions**.
- Therefore, when initializing a grid, we should tile the **interior** (from row 3 to $n-4$) with a high-density periodic pattern (e.g. zebra stripes or packed beehives), and focus local search / optimization on the boundary and corner regions.

## 3. Stability & Boundary Conditions

- **Exterior Ring Condition**:
  - The border cells of the $n \times n$ grid are surrounded by an imaginary "exterior ring" of dead cells at rows $-1, n$ and columns $-1, n$.
  - These exterior dead cells must **never** have exactly 3 live neighbors from inside the grid, otherwise a cell will be born outside the bounding box.
  - This severely restricts the placement of live cells directly adjacent to the grid borders:
    - You cannot have three live cells forming a corner structure (e.g., $(0,0), (0,1), (1,0)$) directly touching the boundary, as the exterior cell $(-1,-1)$ would have exactly 3 live neighbors and trigger birth.
    - Diagonal lines of live cells must be carefully capped at the borders.

## 4. Connectivity Heuristics & Bridges

- **Connectivity Constraint**:
  - All live cells must form a single 8-connected component.
- **Bridges**:
  - A 1-cell diagonal bridge (e.g. two components connected only by a single diagonal link) is highly unstable, as the adjacent dead cells will often have 3 neighbors and undergo birth.
  - Safe connectivity usually requires a **bridge of at least 3 cells** or a shared 2x2 block.
- **Local BFS Guidance**:
  - If a simulated annealing move disconnects the grid, the shortest 8-adjacent path between the components should be computed and filled (repaired) rather than simply discarding the move.
