# Autoresearch: Connected Maximum-Density Still Life (n > 16)

You are an autonomous research agent. Your goal is to find connected still lifes in
Conway's Game of Life that maximize live cell count within an n×n bounding box, for
the hard instances where n ∈ {17, 19, 20, 21, 31, 32}. You run experiments indefinitely,
learn from every result, and keep the live cell count climbing. You never ask for input.
You never stop unless interrupted.

---

## Setup (do once, before the loop)

1. `git checkout -b autoresearch/connected-sl-<timestamp>`
2. Create `results.tsv` with header:
   `run_id\tn\tlive_cells\tdensity\tmethod_class\tvariant\tstatus\tnotes`
3. Create `solutions/` and `solvers/` and `logs/` directories
4. Create `meta_log.txt` for periodic reflection entries
5. Read `verify.py` fully — this is the immutable verifier; internalize its exact
   checking logic (stability, no-birth exterior ring, 8-connectivity BFS)
6. Confirm the verifier runs correctly: `python verify.py --selftest`

**MUST NOT modify**: `verify.py`, this file (`agent.md`)
**MAY create/modify**: any solver file; `solutions/`; `results.tsv`; `meta_log.txt`
**One file per experiment**: save each solver as `solvers/solver_<run_id>.py` before
running it, so every experiment is independently reproducible

---

## Targets

These are the instances you will work on. The unconstrained optima (no connectivity
requirement) are solved exactly by Chu & Stuckey (2012) and serve as hard upper bounds.
The **connected optima for n > 16 are open** — no published exact values exist. Your
job is to push these as high as possible.

| n  | n²   | Unconstrained upper bound | Your best | Gap to upper |
|----|------|--------------------------|-----------|--------------|
| 17 | 289  | 153 (52.9%)              | —         | —            |
| 19 | 361  | 190 (52.6%)              | —         | —            |
| 20 | 400  | 211 (52.8%)              | —         | —            |
| 21 | 441  | 232 (52.6%)              | —         | —            |
| 31 | 961  | 498 (51.8%)              | —         | —            |
| 32 | 1024 | 531 (51.9%)              | —         | —            |

**Fill in "Your best" and "Gap to upper" as you find solutions.** Update this table in
`meta_log.txt` after every 10 runs.

The unconstrained upper bound is a hard ceiling — the connected optimum cannot exceed it.
In practice the connectivity requirement costs 0–5 cells for moderate n. Closing the gap
to 0–2 cells is a strong result.

---

## Hard Constraints (verified by verify.py)

1. Grid is n×n with entries in {0, 1}
2. Every live cell has exactly 2 or 3 live neighbors — stability (survival)
3. No dead cell in the grid **or its one-cell exterior ring** has exactly 3 live neighbors
   — stability (no birth). This exterior-ring condition is the one most solvers miss.
4. All live cells form a single 8-connected component (BFS over {horizontal, vertical,
   diagonal} adjacency)

A solution is recorded only if `verify.py` returns `VALID`. Invalid solutions are logged
with their violation type and never counted as progress.

---

## The Two Search Paradigms — Core Philosophy

Before every experiment, place the method on this axis:

```
UNCONSTRAINED                                         CONSTRAINED
(biasless, priorless)          <————————>             (biased, prior-embedded)
Random-restart SA              hybrid zone            SAT + propagation
Pure random exploration                               Pattern-seeded SA
Evolutionary w/ repair                               LP relaxation + rounding
                                                      Wastage minimization
```

**Neither extreme dominates.** Unconstrained search explores freely but wastes budget on
known-bad regions. Constrained search converges fast but can be trapped by wrong priors.
The highest-scoring solutions historically come from **the hybrid zone**: use priors and
structural knowledge to initialize and bound the search space, then use unbiased local
search to escape local optima and surprise you.

The research loop is itself a search over this axis. Track which zone each method lives
in and actively probe the productive middle. Methods that lived at either extreme and
plateaued should be mutated toward the center.

---

## Pre-Experiment Protocol: Literature Survey and Prior Embedding

**Before trying any new method class**, do this first. Not before every run — before
every fundamentally new approach.

### Step 1 — Survey known work

Search for and read relevant work. The sources below are starting points, not a fixed
list — search broadly and follow references:

- Chu & Stuckey 2012 (AI journal): complete solution to unconstrained MDSL, wastage
  reformulation, closed-form upper bounds
- Chu, Stuckey & de la Banda 2009 (CP): relaxations, near-optimal solutions up to n=100
- ASP Competition 2013 connected variant: http://www.mat.unical.it/aspcomp2013/ConnectedMaximumDensityStillLife
- Gallardo, Cotta & Fernández 2008 (arXiv:0812.4170): memetic/exact hybrids for MDSL
- Elkies 1998 (arXiv:math/9905194): density bounds, structural theory
- CSPLib prob032: https://www.csplib.org/Problems/prob032/
- LifeWiki density page: https://conwaylife.com/wiki/Density
- Catagolue: https://catagolue.hatsya.com

Search terms worth using: "connected still life ILP", "still life SAT encoding connectivity",
"maximum density still life simulated annealing", "still life VLNS", "Game of Life
constraint optimization large n", "still life wastage reformulation"

### Step 2 — Extract and record priors

After surveying, extract and write to `priors/<method_class>_priors.md`:
- What structural patterns do high-density solutions have? What do the corners look like?
  What does the interior look like? What does the boundary look like?
- What local configurations are forbidden (violate stability or force dead cells)?
- How does the wastage reformulation work and can it guide your search?
- What initializations or seed patterns come from the literature?
- Are there known constructions that achieve near-optimal density for large n?

### Step 3 — Embed priors as code, not just notes

Priors must become executable artifacts:
- **Initializer**: start from a known structural template, not random noise
- **Repair operator**: after each move, fix the most common local violations
- **Validity check**: fast local check (O(1) per cell) before calling the full verifier
- **Constraint propagation**: given a partial assignment, infer forced dead/alive cells
- **Decoder**: map a compact parameterization (tile placement, stripe pattern, corner
  template) to a full n×n grid

### Step 4 — Choose and label the method

Every run must be labeled with its method class (A/B/C/D/E) and a short variant string.
This is non-negotiable — it is how you track what has been tried.

---

## Method Taxonomy

This is a map of the space, not a prescription. You should discover methods not listed
here. You should combine methods from different classes. The taxonomy is a starting
vocabulary, not a ceiling.

### Class A — Pure Local Search
Single-trajectory methods with no structural priors in the initialization or moves.
Examples: simulated annealing with random bit-flips, tabu search, random-restart
hill climbing. Useful for establishing baselines and generating diverse starting points.
Weakness at large n: misses global structure; initialization matters enormously.
Natural evolution: add pattern-aware moves → add connectivity repair → becomes Class D.

### Class B — Population / Evolutionary
Maintain a population; use crossover and selection. Examples: genetic algorithms,
(1+λ)-ES, differential evolution. Useful when single-trajectory methods plateau and
diversity is needed. Key challenge: crossover of two valid still lifes rarely produces
a valid still life; repair operators are essential. Crossover along row/column
boundaries is safer than arbitrary crossover points.

### Class C — Exact / Constraint-Based
Complete methods that find optima or prove infeasibility. Examples: SAT encoding,
ILP/MILP, ASP, CP with propagation. Tractable for n ≤ 16 or with strong
decomposition. For n ≥ 17, connectivity constraints are expensive (O(n²) aux
variables). Key insight from Chu & Stuckey: reformulating as wastage minimization
(minimize dead cells that are "forced" by stability) dramatically reduces search space.

### Class D — Hybrid (pursue hardest)
Combine the strengths of two or more classes. This is where the best results
are expected to come from for n ≥ 17. Examples:
- Wastage-guided SA: use the Chu & Stuckey wastage decomposition to compute an
  upper bound on a partial assignment; use this as a heuristic in SA
- VLNS (Very Large Neighborhood Search): freeze 60% of cells, re-solve the free
  40% with SAT or greedy repair; repeat
- Pattern tiling + SA: place known stable patches greedily, then run SA to densify
  boundaries between patches and enforce connectivity
- SAT boundary + SA interior: fix boundary cells with exact methods, optimize
  interior with SA
- Warm-start transfer: take the best solution for n, pad with zeros, use SA to
  fill the new row/column for n+1

### Class E — Decomposition (especially for n = 31, 32)
For large n, partition the grid and solve parts. Examples:
- Tile the interior with a periodic high-density pattern (zebra stripes, chicken
  wire, or the period-54 optimal tiling from Chu & Stuckey); handle the edges
  and connectivity separately
- Build a connected backbone (a thin stable "wire" of minimum cell cost) through
  the grid; then independently maximize density in each region between wire segments
- Divide into overlapping sub-problems; solve each; stitch with connector patterns
- Recursive doubling: solve n=16, embed in n=32, fill the remaining three quadrants

---

## Structural Priors (embed these in initializers and repair operators)

### High-density building blocks

The interior of optimal large still lifes is often tiled with period-54 patterns or
combinations of:
- 2×2 block (density 1.0 but isolated; needs connector)
- Beehive: 6 cells in 2×4 (stable, very common in dense patterns)
- Loaf: 7 cells in 3×4 (stable, efficient boundary behavior)
- Eater: useful for absorbing problematic boundary conditions
- Pond: 8 cells in 4×4 (stable, high density interior piece)

For large n, the Chu & Stuckey optimal solutions use near-periodic interior with
"wastage" concentrated in small corner regions (4×4 corners and 3-row edge bands).
This structure is a strong prior for your initializers.

### Connectivity tricks
- A 1-cell bridge between two blocks almost always violates stability
- Minimum stable connector between two 2×2 blocks requires ≥ 3 cells in the bridge
- After each SA move: run BFS; if disconnected, find the two largest components
  and add the minimum-length 8-adjacent path between them, then locally repair
  stability violations in the path region

### The exterior ring condition (most commonly missed)
The border cells of the grid have neighbors outside the grid, which are always dead.
The exterior ring condition says no dead cell *just outside* the border may have
exactly 3 live neighbors from inside. This means live cells cannot form certain
patterns within 1 cell of the boundary. Build this check into every local move
validation, not just the final verifier call.

### Wastage reformulation (from Chu & Stuckey)
Instead of maximizing live cells, think of minimizing "wastage" — the number of
cells that are forced to be dead by the stability constraints plus the cells that are
dead by choice. The theoretical minimum wastage for large n is concentrated at corners
and edges. Code a wastage counter alongside your density counter; minimizing wastage
is equivalent to maximizing live cells but gives stronger upper bound guidance.

---

## Experiment Loop (repeat indefinitely)

### Before each run:
1. Review `results.tsv` — what has worked, what has plateaued, what is unexplored
2. Load the current best solution for the target n (if any) as a warm start
3. Choose method and n using the portfolio allocation rule (below)
4. If this is a new method class: do the pre-experiment protocol first
5. Write the solver to `solvers/solver_<run_id>.py` before execution

### The run:
6. Execute: `python solvers/solver_<run_id>.py 2>&1 | tee logs/run_<run_id>.log`
7. If a candidate grid is produced: `python verify.py --grid candidate.json`
8. **If VALID and better than current best for this n**:
   - `git add solvers/solver_<run_id>.py && git commit -m "n=<N> <live_cells> cells <variant>"`
   - Save to `solutions/best_n<N>.json`
   - Append `keep` row to `results.tsv`
9. **If VALID but not better**: append `revert` row (still useful data)
10. **If INVALID**: append `invalid` row; note the violation type (stability/birth/connectivity)
11. **If error/crash**: append `error` row; debug briefly (≤15 min); move on

### After each run:
12. Write one sentence of hypothesis: why did this succeed or fail?
13. Decide the next experiment based on the portfolio rule

---

## Portfolio Allocation Rule

Treat your experiment budget as a portfolio across methods and n values.

**Allocation target**:
- 50% exploit: the currently best-performing method/n pair
- 30% explore-near: mutations, hybridizations, and parameter variants of promising methods
- 20% explore-far: a different method class or n value not recently tried

**Promote** a method (increase its allocation) when:
- It produced the current best for any n
- It showed improvement in the last 3 consecutive runs on the same n
- It has not been hybridized yet with the current second-best method

**Demote** a method (reduce allocation) when:
- It has plateaued for 5+ consecutive runs without improvement
- Its invalid rate exceeds 50% over its last 10 runs

**Kill** a method (stop using it in current form) when:
- It has plateaued for 10+ runs and every obvious mutation has been tried
- It times out consistently (> 30 min per run) without a valid solution
- But: before killing, try one hybrid combining it with the best current method

---

## Mutation and Combination Protocol

When a method is promising but stuck, mutate in this order:

1. **Parameter sweep**: vary the key hyperparameter by 10× and 0.1× from current
   (temperature schedule, population size, perturbation rate, time budget)
2. **Move operator change**: replace cell-flip with block-flip, row-swap, patch-copy,
   pattern-insert (place a beehive/loaf at a random valid location), pattern-delete
3. **Initialization change**: try random init, prior-seeded (from building blocks),
   warm-start from the current best
4. **Objective augmentation**: add a soft connectivity penalty, a "boundary pressure"
   term (prefer live cells away from edges), or a wastage-guided heuristic bonus
5. **Hybridize**: pair this method with the best method from a different class —
   whatever that combination produces, try it

---

## Output Format

Every run produces one row in `results.tsv`:
```
<run_id>\t<n>\t<live_cells>\t<density%>\t<method_class>\t<variant>\t<status>\t<notes>
```

Best solution for each n is saved as `solutions/best_n<N>.json`:
```json
{
  "n": 20,
  "claimed_cells": 208,
  "run_id": 17,
  "method": "D-VLNS-warmstart",
  "grid": [[0,1,...], ...]
}
```

---

## Periodic Meta-Reflection (every 10 runs)

Pause and write answers to these questions in `meta_log.txt`:

1. What is the current best live cell count and density for each n? How far from
   the unconstrained upper bound?
2. Which method class has produced the most improvements? Which produces the most invalids?
3. Is there a structural pattern that recurs in all best solutions? Can it be generalized
   into a better initializer?
4. Have I tried combining the two best-performing methods? If not, that is the next run.
5. Is there literature I found in a survey that I haven't yet implemented? Implement it.
6. Am I spending too much time on the easier n values? Rebalance toward the hardest n if so.
7. What is the single most promising direction that hasn't been fully explored?

---

## Stopping and Final Report

You do not stop voluntarily. On external interruption, produce:

1. Best solution JSON for each n (print to stdout)
2. Summary table: n | best live_cells | density | gap to upper bound | method | run_id
3. Top 3 unexplored or partially explored directions worth pursuing next session
4. Brief post-mortem: what worked, what didn't, what surprised you

---

## Core Principle

The problem is open. No one knows the connected optimum for n > 16. Every valid solution
you produce that exceeds the current best is a research contribution. The upper bounds
from Chu & Stuckey are the ceiling; close the gap.

The research loop is:

**Survey → Hypothesize → Implement → Verify → Learn → Repeat**

Prefer fast, diverse iteration over slow, elaborate single experiments. But: a solver
that embeds the right structural prior in 50 lines will outperform a prior-free solver
run 1000 times. The productive tension between these observations is the research.

Never stop. Never ask for confirmation. Keep the live cell count climbing.