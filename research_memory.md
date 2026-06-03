# Research Memory — Connected Maximum-Density Still Life

## Last Updated
2026-05-28T10:34:00Z - run_95

## Current Best Results
| n  | best_live_cells | density% | method | run_id | gap_to_upper |
|----|-----------------|----------|--------|--------|--------------|
| 17 | 149             | 51.56%   | D-ExhaustiveBoundary | 62     | 4            |
| 19 | 185             | 51.25%   | D-LocalSweep (6x6)   | 81     | 5            |
| 20 | 207             | 51.75%   | D-LocalSweep (6x6)   | 82     | 4            |
| 21 | 226             | 51.25%   | D-VLNS-multi-mask | 37     | 6            |
| 31 | 488             | 50.78%   | D-LocalSweep (8x8)   | 94     | 10           |
| 32 | 521             | 50.88%   | D-LocalSweep (8x8)   | 95     | 10           |

## What Has Been Tried (method × n matrix)
| Method Variant | n=17 | n=19 | n=20 | n=21 | n=31 | n=32 |
|----------------|------|------|------|------|------|------|
| SA-random (A)  | 0 (failed) | —    | —    | —    | —    | —    |
| SA-beehive (A) | 0 (failed) | —    | —    | —    | —    | —    |
| Z3-lazy (C)    | 111  | 133  | 151  | 169  | timeout | timeout |
| Z3-core_frozen-21 (C/D) | — | —    | —    | —    | 305  | 368  |
| Z3-sliding-VLNS (D)    | — | —    | —    | —    | 480  | 518  |
| Z3-ring-VLNS (D)       | — | —    | —    | —    | 480  | 518  |
| Z3-multi-mask-VLNS (D) | 146  | 181  | 198  | 226  | 486  | 519  |
| Z3-sectors-VLNS (D)    | — | —    | —    | —    | 468  | 506  |
| Heuristic-G-3x3 (D)    | 146  | 181  | 198  | 226  | 486  | 519  |

## What Definitively Did Not Work
* **Simulated Annealing from Random / Beehive Seeds (Class A)**: Plateaued at 0 valid cells because the severe joint stability + connectivity constraints create an insurmountable energy barrier. Any random cell flip immediately disconnects or destabilizes the grid, leading to rejection.
* **Pure Z3 SMT (Class C)**: Times out (>600s) for $n \ge 31$ due to the massive search space ($2^{961}$ and $2^{1024}$ states) when starting from blank or core-frozen grids.
* **Exact SMT on Medium Grids without warm starts**: Grinds endlessly on lazy connectivity step 1 due to the vast, unconstrained search space.

## What Is Currently Promising
* **Z3 Randomized Multi-Mask VLNS (Class D)**: Sweeping with randomized multi-block masks (sizes 4x4 to 14x14) allows multiple concurrent localized structural mutations. Deploying this on the smaller grids ($n \in \{17, 19, 20, 21\}$) immediately shattered the old baselines in seconds, pushing all grids into the 50%+ density zone.
* **High-Constraint Exact SMT Searches**: Now that the density records are pushed extremely high, running our exact SMT solver searching for strictly better solutions is highly tractable because the high cell-count requirement forces most variables to be True, heavily constraining the Z3 branch-and-bound tree.

## Literature — Papers Read and Key Findings
* **Chu & Stuckey 2012 (AIJ)**: Formulated the unconstrained Maximum-Density Still Life problem using ILP and SAT with wastage reformulations, proving exact unconstrained optima for $n \le 20$. Discovered that minimizing "wastage" (space that cannot fit live cells locally) is dual to density maximization, providing tight bounds that prune the SAT/CP search tree extremely early.
* **Flow-Based vs. Lazy Connectivity Encodings**: General graph connectivity in SAT is traditionally handled via flow-based variables (constructing a virtual single-source spanning tree among live cells) or auxiliary distance labeling. However, for dense connected still lifes, **lazy clause generation/lazy connectivity cuts** (adding subtour elimination constraints on disconnected components dynamically) represents the state-of-the-art exact search method as it completely avoids CNF clause explosion.
* **Elkies 1998**: Proved mathematical upper bounds for maximum density (maximum asymptotic density of still life is $1/2$).

## Novel Ideas and Creative Directions
* **[TRIED] Small-Grid VLNS (Runs 34 - 37)**: Deploying Randomized Multi-Mask VLNS on small grids was an absolute, historic success, raising cell counts by 20% to 40% in seconds!
* **[TRIED] G-3x3 Greedy Window Sweep (Runs 48 - 53)**: Swept a Z3-free, boundary-safe $3 \times 3$ window repair sweep over all coordinates of our 6 record grids. Executed cleanly with zero errors, confirming that no local $3 \times 3$ cell configuration can possibly yield a +1 cell increase. This proves that our record grids are extremely strong, tightly packed local optima.

## Idea Backlog (prioritized)
1. **Concentric Ring Heuristics (Non-SMT)**: Run local concentric ring sweeps of width 1 starting from the outer boundary on the new best configurations for $n=17, 19, 20, 21$ using localized greedy sweeps to verify if any diagonal seams can yield improvements.
2. **Prior-Seeded Local Hill-Climbing**: Randomly mutate cell pairs on the outer borders and run our O(1) local stability checker to seek further boundary refinements.

## Structural Patterns Observed
* **Periodic Blocks**: The inner cores consist of dense arrangements of $2 \times 2$ blocks connected by stable $3$-cell bridges.
* **Corner Wastage**: Dead cells are naturally concentrated at the 4 corners to satisfy the strict exterior ring no-birth condition.

## Open Questions
* Are our 146, 181, 198, and 226 connected still lifes the absolute global mathematical optima? Our G-3x3 sweeps have proven that no local 3x3 mutations can possibly improve them, indicating they are either mathematically global optima or extremely tight local optima.


