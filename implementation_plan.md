# Exhaustive Boundary Ring & Sector VLNS Optimization Plan

Following your approval and grant of autonomy, we propose executing **Exhaustive Boundary Ring & Sector VLNS Sweeps (E-BRS-VLNS)** across all 6 target grid sizes ($n \in \{17, 19, 20, 21, 31, 32\}$). 

Since our periodic inner cores are highly optimized, all remaining potential gains lie along the boundary seams and corner wastage zones. By focusing exclusively on structured boundary rings and sectors (quadrants, wedges, and bands) with an extended **300-second (5 minutes) timeout** and **removing the plateau rule**, we will perform an exhaustive Z3 search over all boundary interface variable sets to squeeze out any final $+1$ cell improvements.

---

## User Review Required

> [!NOTE]
> * **Autonomy and Record Protection**: As requested, all sweeps will warm-start directly from the current world records (`solutions/best_n<N>.json`). The solver will only overwrite the solution if Z3 finds a strictly better valid layout, ensuring zero risk of losing our historic breakthroughs.
> * **Plateau Rule Removal**: We are disabling the plateau rule completely. The solver will exhaustively check every single mask in the pool to ensure no boundary seam refinement is left untested.
> * **Background Execution**: Since we are using a 300-second timeout, iterations that hit a timeout will take exactly 5 minutes. To maximize velocity, we will execute the sweeps in parallel background tasks.

---

## Proposed Changes

### Component: Solvers and Heuristics

#### [NEW] [solver_exhaustive_boundary.py](file:///C:/Users/Siddharth/Desktop/autoresearch/solvers/solver_exhaustive_boundary.py)
Create a specialized solver script that:
1. Generates a structured mask pool consisting exclusively of:
   * **Concentric Rings** (width 1 and width 2) starting from the outer boundary.
   * **Boundary Sectors** (4 quadrants, 4 diagonal wedges, horizontal/vertical edge bands).
2. Disables the 50-iteration plateau rule to ensure exhaustive coverage of the mask pool.
3. Sets a high timeout budget of 300 seconds per Z3 check.
4. Auto-updates the target cell count dynamically upon finding any improved layout, continuing the sweep to seek subsequent gains.

---

### Component: Documentation and Tracking

#### [MODIFY] [task.md](file:///C:/Users/Siddharth/Desktop/autoresearch/task.md)
Update the checklist to track Phase 8 (Exhaustive Boundary sweeps for all 6 grids).

---

## Verification Plan

### Automated Tests
* Validate all record improvements immediately using our immutable verification suite:
  ```bash
  python verify.py --grid solutions/best_n17.json
  python verify.py --grid solutions/best_n19.json
  python verify.py --grid solutions/best_n20.json
  python verify.py --grid solutions/best_n21.json
  python verify.py --grid solutions/best_n31.json
  python verify.py --grid solutions/best_n32.json
  ```

### Manual Verification
* View text representations of any improved grids to trace re-alignments in boundary cap seams and corner dead cell placements.
