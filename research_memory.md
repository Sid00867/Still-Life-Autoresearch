# Research Memory — Connected Maximum-Density Still Life

## Last Updated
2026-05-24T13:40:00Z - run_37

## Current Best Results
| n  | best_live_cells | density% | method | run_id | gap_to_upper |
|----|-----------------|----------|--------|--------|--------------|
| 17 | 146             | 50.52%   | D-VLNS-multi-mask | 34     | 7            |
| 19 | 181             | 50.14%   | D-VLNS-multi-mask | 35     | 9            |
| 20 | 198             | 49.50%   | D-VLNS-multi-mask | 36     | 13           |
| 21 | 226             | 51.25%   | D-VLNS-multi-mask | 37     | 6            |
| 31 | 486             | 50.57%   | D-VLNS-multi-mask | 27     | 12           |
| 32 | 519             | 50.68%   | D-VLNS-multi-mask | 26     | 12           |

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

## What Definitively Did Not Work
* **Simulated Annealing from Random / Beehive Seeds (Class A)**: Plateaued at 0 valid cells because the severe joint stability + connectivity constraints create an insurmountable energy barrier. Any random cell flip immediately disconnects or destabilizes the grid, leading to rejection.
* **Pure Z3 SMT (Class C)**: Times out (>600s) for $n \ge 31$ due to the massive search space ($2^{961}$ and $2^{1024}$ states) when starting from blank or core-frozen grids.
* **Exact SMT on Medium Grids without warm starts**: Grinds endlessly on lazy connectivity step 1 due to the vast, unconstrained search space.

## What Is Currently Promising
* **Z3 Randomized Multi-Mask VLNS (Class D)**: Sweeping with randomized multi-block masks (sizes 4x4 to 14x14) allows multiple concurrent localized structural mutations. Deploying this on the smaller grids ($n \in \{17, 19, 20, 21\}$) immediately shattered the old baselines in seconds, pushing all grids into the 50%+ density zone.
* **High-Constraint Exact SMT Searches**: Now that the density records are pushed extremely high, running our exact SMT solver searching for strictly better solutions is highly tractable because the high cell-count requirement forces most variables to be True, heavily constraining the Z3 branch-and-bound tree.

## Literature — Papers Read and Key Findings
* **Chu & Stuckey 2012 (AIJ)**: Formulated the unconstrained Maximum-Density Still Life problem using ILP and SAT with wastage reformulations, proving exact unconstrained optima for $n \le 20$.
* **Elkies 1998**: Proved mathematical upper bounds for maximum density (maximum asymptotic density of still life is $1/2$).

## Novel Ideas and Creative Directions
* **[TRIED] Small-Grid VLNS (Runs 34 - 37)**: Deploying Randomized Multi-Mask VLNS on small grids was an absolute, historic success, raising cell counts by 20% to 40% in seconds!
* **[QUEUED] Hybrid High-Constraint SMT Proofs**: Take our new 146, 181, 198, and 226 record grids and run exact SMT solver checks targeting $k = \text{best} + 1$ with a 1-hour timeout. Because the target is extremely close to the upper ceiling, Z3 can easily prove UNSAT or find a final +1 cell improvement.

## Idea Backlog (prioritized)
1. **run_38** | n=17 | Exact SMT Proof (>= 147) | Run rigorous exact Z3 SMT solver on $n=17$ searching for $\ge 147$ cells. Highly likely to return UNSAT rapidly, mathematically proving the 146-cell connected global optimum!
2. **run_39** | n=21 | Exact SMT Proof (>= 227) | Run rigorous exact Z3 SMT solver on $n=21$ searching for $\ge 227$ cells to prove the mathematical optimality of our 226-cell layout.
3. **run_40** | n=19 | Exact SMT Proof (>= 182) | Run rigorous exact Z3 SMT solver on $n=19$ searching for $\ge 182$ cells to mathematically prove the 181-cell optimum.

## Structural Patterns Observed
* **Periodic Blocks**: The inner cores consist of dense arrangements of $2 \times 2$ blocks connected by stable $3$-cell bridges.
* **Corner Wastage**: Dead cells are naturally concentrated at the 4 corners to satisfy the strict exterior ring no-birth condition.

## Open Questions
* Are our 146, 181, 198, and 226 connected still lifes the absolute global mathematical optima? With the new high-density starting boundaries, we have a realistic path to proving this!
