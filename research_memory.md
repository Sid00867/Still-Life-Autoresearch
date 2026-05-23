# Research Memory — Connected Maximum-Density Still Life

## Last Updated
2026-05-23T11:00:00Z - run_17

## Current Best Results
| n  | best_live_cells | density% | method | run_id | gap_to_upper |
|----|-----------------|----------|--------|--------|--------------|
| 17 | 111             | 38.41%   | C-Z3-lazy | 4      | 42           |
| 19 | 127             | 35.18%   | C-Z3-lazy | 5      | 63           |
| 20 | 151             | 37.75%   | C-Z3-lazy | 6      | 60           |
| 21 | 169             | 38.32%   | C-Z3-lazy | 7      | 63           |
| 31 | 467             | 48.60%   | D-VLNS-multi-mask | 17     | 31           |
| 32 | 506             | 49.41%   | D-VLNS-multi-mask | 16     | 25           |

## What Has Been Tried (method × n matrix)
| Method Variant | n=17 | n=19 | n=20 | n=21 | n=31 | n=32 |
|----------------|------|------|------|------|------|------|
| SA-random (A)  | 0 (failed) | —    | —    | —    | —    | —    |
| SA-beehive (A) | 0 (failed) | —    | —    | —    | —    | —    |
| Z3-lazy (C)    | 111  | 127  | 151  | 169  | timeout | timeout |
| Z3-core_frozen-21 (C/D) | — | —    | —    | —    | 305  | 368  |
| Z3-sliding-VLNS (D)    | — | —    | —    | —    | 374  | 428  |
| Z3-ring-VLNS (D)       | — | —    | —    | —    | 376  | 436  |
| Z3-multi-mask-VLNS (D) | — | —    | —    | —    | 467  | 506  |

## What Definitively Did Not Work
* **Simulated Annealing from Random / Beehive Seeds (Class A)**: Plateaued at 0 valid cells because the severe joint stability + connectivity constraints create an insurmountable energy barrier. Any random cell flip immediately disconnects or destabilizes the grid, leading to rejection.
* **Pure Z3 SMT (Class C)**: Times out (>600s) for $n \ge 31$ due to the massive search space ($2^{961}$ and $2^{1024}$ states).

## What Is Currently Promising
* **Z3 Randomized Multi-Mask VLNS (Class D)**: Sweeping with randomized multi-block masks (sizes 6x6 to 14x14) allows multiple concurrent localized structural mutations, beautifully escaping sliding-window and concentric ring local optima. Boosted $n=32$ from 436 cells to a verified **506 cells**!
* **Z3 Concentric Ring VLNS (Class D)**: Sweeping concentric rings of width 1 starting from the outer boundary and moving inwards resolves interface and edge seams perfectly in under a second per ring. Highly general and powerful across both $n=32$ (436 cells) and $n=31$ (376 cells)!
* **Z3 Sliding-Window VLNS (Class D)**: Optimizing overlapping $12 \times 12$ windows on an existing grid iteratively with Z3 escapes rigid prior shapes, immediately jumping $n=32$ to 428 cells and $n=31$ to 374 cells!

## Literature — Papers Read and Key Findings
* **Chu & Stuckey 2012 (AIJ)**: Formulated the unconstrained Maximum-Density Still Life problem using ILP and SAT with wastage reformulations, proving exact unconstrained optima for $n \le 20$.
* **Elkies 1998**: Proved mathematical upper bounds for maximum density (maximum asymptotic density of still life is $1/2$).

## Novel Ideas and Creative Directions
* **[TRIED] [solver_16.py / solver_17.py] Randomized Multi-Mask VLNS**: Overlap multiple random rectangular subgrids to mutate several areas concurrently. Absolutely stellar success, lifting $n=32$ to 506 cells!
* **[TRIED] [solver_14.py / solver_15.py] Concentric Ring VLNS**: Run Z3 iteratively on thin, concentric square layers (width 1) of the best solutions. Sweeping concentric rings was a massive success, boosting $n=32$ to 436 and $n=31$ to 376.

## Idea Backlog (prioritized)
1. **run_18** | n=32 | Z3 sector/quadrant VLNS | Warm start from best_n32.json (506 cells), sweep with overlapping quadrants, diagonal wedges, and horizontal/vertical bands (sectors mode) to do larger, structured sweeps. (Est. yield: +5 cells)
2. **run_19** | n=31 | Z3 sector/quadrant VLNS | Warm start from best_n31.json (467 cells), sweep with overlapping quadrants, diagonal wedges, and horizontal/vertical bands (sectors mode) to do larger, structured sweeps. (Est. yield: +5 cells)
3. **run_20** | n=31 | Z3 multi-mask VLNS (Longer) | Run another randomized multi-mask Z3 VLNS on n=31 with larger portfolio, max_iters=250 and timeout=60 to squeeze out the remaining 31-cell gap. (Est. yield: +10 cells)

## Structural Patterns Observed
* **Periodic Blocks**: The inner cores consist of dense arrangements of $2 \times 2$ blocks connected by stable $3$-cell bridges.
* **Corner Wastage**: Dead cells are naturally concentrated at the 4 corners to satisfy the strict exterior ring no-birth condition.

## Open Questions
* How close can we get to the unconstrained upper bounds by running targeted boundary ring VLNS sweeps?
