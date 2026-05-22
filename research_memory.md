# Research Memory — Connected Maximum-Density Still Life

## Last Updated
2026-05-22T22:37:00Z - run_12

## Current Best Results
| n  | best_live_cells | density% | method | run_id | gap_to_upper |
|----|-----------------|----------|--------|--------|--------------|
| 17 | 111             | 38.41%   | C-Z3-lazy | 4      | 42           |
| 19 | 127             | 35.18%   | C-Z3-lazy | 5      | 63           |
| 20 | 151             | 37.75%   | C-Z3-lazy | 6      | 60           |
| 21 | 169             | 38.32%   | C-Z3-lazy | 7      | 63           |
| 31 | 305             | 31.74%   | C-Z3-core_frozen-21 | 10 | 193   |
| 32 | 428             | 41.80%   | D-VLNS-sliding | 12     | 103         |

## What Has Been Tried (method × n matrix)
| Method Variant | n=17 | n=19 | n=20 | n=21 | n=31 | n=32 |
|----------------|------|------|------|------|------|------|
| SA-random (A)  | 0 (failed) | —    | —    | —    | —    | —    |
| SA-beehive (A) | 0 (failed) | —    | —    | —    | —    | —    |
| Z3-lazy (C)    | 111  | 127  | 151  | 169  | timeout | timeout |
| Z3-core_frozen-21 (C/D) | — | —    | —    | —    | 305  | 368  |
| Z3-sliding-VLNS (D)    | — | —    | —    | —    | —    | 428  |

## What Definitively Did Not Work
* **Simulated Annealing from Random / Beehive Seeds (Class A)**: Plateaued at 0 valid cells because the severe joint stability + connectivity constraints create an insurmountable energy barrier. Any random cell flip immediately disconnects or destabilizes the grid, leading to rejection.
* **Pure Z3 SMT (Class C)**: Times out (>600s) for $n \ge 31$ due to the massive search space ($2^{961}$ and $2^{1024}$ states).

## What Is Currently Promising
* **Z3 Sliding-Window VLNS (Class D)**: Optimizing overlapping $12 \times 12$ windows on an existing grid iteratively with Z3 escapes rigid prior shapes, immediately jumping the $n=32$ density from 368 to 428 cells! This is the most promising optimization tool for large grids.
* **VLNS / Active Border Padding**: Allowing Z3 to modify a larger transition zone (e.g. `freeze_depth > 0`) is highly promising to merge the core and boundary even more seamlessly.

## Literature — Papers Read and Key Findings
* **Chu & Stuckey 2012 (AIJ)**: Formulated the unconstrained Maximum-Density Still Life problem using ILP and SAT with wastage reformulations, proving exact unconstrained optima for $n \le 20$.
* **Elkies 1998**: Proved mathematical upper bounds for maximum density (maximum asymptotic density of still life is $1/2$).

## Novel Ideas and Creative Directions
* **[TRIED] [solver_012.py] Concentric Band / Overlapping Subgrid VLNS**: Run Z3 iteratively on small active windows (e.g., sliding $12 \times 12$ or concentric rings) of the current best solutions. Proved extremely successful on $n=32$, boosting cells from 368 to 428. Ready to apply to $n=31$.

## Idea Backlog (prioritized)
1. **run_13** | n=31 | Z3 concentric VLNS | Warm start from best_n31.json, keep a sliding mask active to squeeze out boundary wastage. (Est. yield: +30 cells)
2. **run_14** | n=32 | Z3 ring/random VLNS | Warm start from best_n32.json (428 cells), sweep with ring or random block masks. (Est. yield: +5 cells)

## Structural Patterns Observed
* **Periodic Blocks**: The inner $21 \times 21$ core consists of a dense, symmetric arrangement of $2 \times 2$ blocks connected by stable $3$-cell bridges.
* **Corner Wastage**: Dead cells are naturally concentrated at the 4 corners to satisfy the strict exterior ring no-birth condition.

## Open Questions
* Can a sliding active mask in Z3 escape the rigid shape of the frozen $21 \times 21$ core?
