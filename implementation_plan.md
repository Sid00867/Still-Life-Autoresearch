# Symmetry-Enforced Search & High-Intensity Hybrid VLNS Sweep Plan

We propose a comprehensive strategy to continue improving solutions for all grid sizes ($n \in \{17, 19, 20, 21, 31, 32\}$). Our strategy focuses on two primary directions:
1. **Symmetry-Enforced SMT Search & Symmetric Repair**: For small-to-medium grids ($n \in \{17, 19, 20, 21\}$), we will execute exact global searches under diagonal symmetry, as well as symmetric reflection and local repair, to find highly structured and dense symmetric still lifes.
2. **High-Intensity Hybrid VLNS Sweeps**: For large grids ($n \in \{31, 32\}$), we will execute highly intensive Hybrid VLNS sweeps warm-starting from our current records (486 and 520 cells) with a 120-second timeout per Z3 check, interleaving rings, quadrant/band sectors, and randomized block mutations.

---

## User Review Required

> [!IMPORTANT]
> * **Autonomy and Record Safety**: Every optimization run is structured to strictly require the cell count to be *strictly greater* than the current record to overwrite `solutions/best_n<N>.json`. Therefore, our record results are 100% protected against regression.
> * **Symmetric Solutions**: If a symmetric search finds a highly dense solution that does not beat the asymmetric record, it will be saved separately to `solutions/best_n<N>_symmetric_<run_id>.json`. This allows us to discover and document the best symmetric configurations alongside global optima!
> * **Long Execution Time**: Since some of these runs use extended Z3 timeouts (up to 300s or 600s), we will run them in the background as asynchronous tasks. We will use the `schedule` tool to wake up periodically and check on progress.

---

## Proposed Changes

### Component: Documentation & Clean-up

#### [MODIFY] [results.tsv](file:///C:/Users/Siddharth/Desktop/autoresearch/results.tsv)
Synchronize the results table by documenting Runs 62–67 (Exhaustive Boundary Sweeps) to complete Phase 8.

#### [MODIFY] [task.md](file:///C:/Users/Siddharth/Desktop/autoresearch/task.md)
Update the task checklist to represent the active status of Phase 9 (Symmetry-Enforced SMT Search) and define Phase 10 (Symmetric Reflection & Local Repair) and Phase 11 (High-Intensity Hybrid VLNS Sweeps).

---

### Component: Optimization Runs

#### [RUN] Symmetry-Enforced Global SMT Search (Phase 9)
Execute `solver_symmetric.py` under diagonal symmetry to find optimal symmetric grids:
* **$n=17$ (Run 68)**: Target $\ge 140$ cells, diagonal symmetry, timeout 120s.
* **$n=19$ (Run 69)**: Target $\ge 170$ cells, diagonal symmetry, timeout 180s.
* **$n=20$ (Run 70)**: Target $\ge 190$ cells, diagonal symmetry, timeout 180s.
* **$n=21$ (Run 71)**: Target $\ge 210$ cells, diagonal symmetry, timeout 180s.

#### [RUN] Symmetric Reflection & Local Repair (Phase 10)
Execute `solver_symmetric_repair.py` to symmetrize our best asymmetric configurations and run local Z3 repair:
* **$n=17, 19, 20, 21$ (Runs 72–75)**: Symmetrize current records, identify violating cells, generate symmetric active masks with radius=2, and repair via Z3.

#### [RUN] High-Intensity Hybrid VLNS Sweeps (Phase 11)
Execute `solver_hybrid_vlns.py` on large grids warm-starting from the current global records:
* **$n=31$ (Run 76)**: Warm-start from `best_n31.json` (486 cells), timeout 120s, 300 iterations, diverse random blocks (up to $16 \times 16$).
* **$n=32$ (Run 77)**: Warm-start from `best_n32.json` (520 cells), timeout 120s, 300 iterations, diverse random blocks (up to $16 \times 16$).

---

## Verification Plan

### Automated Tests
Run `verify.py` on any newly discovered configurations to guarantee:
1. Correct $n \times n$ shape and binary cell values.
2. Complete Game of Life stability (both survival and no birth conditions, including the exterior boundary).
3. Continuous 8-connectivity of all live cells.

```bash
python verify.py --grid candidate.json
```

### Manual Verification
* Inspect text representations of symmetric grids to confirm visual alignment along the main diagonal axis.
* Update `results.tsv` and `research_memory.md` with final cell counts and densities.
