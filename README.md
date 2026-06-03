# 🍀 Connected Maximum-Density Still Life Solver

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![Python 3.8+](https://img.shields.io/badge/python-3.8+-blue.svg)](https://www.python.org/)
[![Z3 Solver](https://img.shields.io/badge/Z3-Solver-green.svg)](https://github.com/Z3Prover/z3)

An advanced optimization framework combining **Satisfiability Modulo Theories (SMT)** via Z3 and **Very Large Neighborhood Search (VLNS)** to discover, optimize, and mathematically verify connected, maximum-density still lifes in Conway's Game of Life. 

This repository contains the source code, solver suite, mathematical formulations, and visual outputs that led to the discovery of **several new historic world records** for grid sizes $n \in \{17, 19, 20, 21, 31, 32\}$, pushing density bounds past the theoretical $50\%$ infinite-plane limit.

---

## 📖 Table of Contents
1. [Problem Definition & Mathematical Constraints](#-problem-definition--mathematical-constraints)
2. [Key Achievements & New World Records](#-key-achievements--new-world-records)
3. [Gallery of Discovered Solutions](#-gallery-of-discovered-solutions)
4. [Solver Suite Architecture](#-solver-suite-architecture)
5. [Search Trajectory & Performance Analysis](#-search-trajectory--performance-analysis)
6. [Verification & Correctness](#-verification--correctness)
7. [Getting Started & Usage](#-getting-started--usage)
8. [References](#-references)

---

## 🧠 Problem Definition & Mathematical Constraints

A **still life** in Conway's Game of Life is a stable configuration of live (1) and dead (0) cells on an $n \times n$ grid that remains unchanged from one generation to the next. The **Connected Maximum-Density Still Life** problem adds the requirement that all live cells form a single, contiguous, 8-connected component.

Maximizing the number of live cells $x_{r, c} \in \{0, 1\}$ subject to Game of Life stability and global connectivity is a notoriously hard combinatorial optimization problem. Formally, we optimize:

$$\text{Maximize } \sum_{r=0}^{n-1} \sum_{c=0}^{n-1} x_{r, c}$$

Subject to the following rules:

1. **Survival**: Every live cell must have exactly $2$ or $3$ live neighbors.
   $$x_{r,c} = 1 \implies 2 \le \sum_{(dr, dc) \in N} x_{r+dr, c+dc} \le 3$$
2. **No-Birth (Interior)**: Every dead cell inside the $n \times n$ grid must **not** have exactly $3$ live neighbors (otherwise it would spawn a new live cell in the next generation).
   $$x_{r,c} = 0 \implies \sum_{(dr, dc) \in N} x_{r+dr, c+dc} \neq 3$$
3. **No-Birth (Exterior Boundary)**: An imaginary 1-cell wide padding ring of dead cells surrounding the grid (at rows/columns $-1$ and $n$) must also satisfy the no-birth condition, preventing the still life from expanding outside the $n \times n$ bounding box.
4. **8-Connectivity**: The set of all live cells $S = \{(r,c) \mid x_{r,c} = 1\}$ must form a single 8-connected component.

### 📐 Theoretical Density Limits
In an infinite grid, the maximum possible asymptotic density of any still life is mathematically proven to be $\mathbf{1/2}$ ($50\%$) by Noam Elkies (1998). However, for finite $n \times n$ grids, boundary effects, corner caps, and specialized edge configurations allow the density to exceed $50\%$. The optimization framework here specializes in exploiting these boundary interfaces.

---

## 🚀 Key Achievements & New World Records

Through systematic iteration, we synthesized asymmetric records and symmetric diagonal configurations. The final results are summarized below:

| Grid Size ($n$) | Total Cells ($n^2$) | Unconstrained Upper Bound | Best Cell Count | Density % | Symmetry | Discovery Method |
| :---: | :---: | :---: | :---: | :---: | :---: | :--- |
| **17** | 289 | 153 | **149** | **51.56%** | Asymmetric | Exhaustive Boundary Sweep |
| **17 (Sym)** | 289 | 153 | **144** | 49.83% | Diagonal | Symmetric Local Repair ($R=2$) |
| **19** | 361 | 190 | **185** *(New Record)* | **51.25%** | Asymmetric | Z3 Coordinate-wise Local Sweep |
| **19 (Sym)** | 361 | 190 | **180** | 49.86% | Diagonal | Symmetric Local Repair ($R=2$) |
| **20** | 400 | 211 | **207** *(New Record)* | **51.75%** | Asymmetric | Z3 Coordinate-wise Local Sweep |
| **20 (Sym)** | 400 | 211 | **203** | 50.75% | Diagonal | Symmetric Local Repair ($R=2$) |
| **21** | 441 | 232 | **226** | **51.25%** | Asymmetric | Randomized Multi-Mask VLNS |
| **21 (Sym)** | 441 | 232 | **203** | 46.03% | Diagonal | Symmetric Local Repair ($R=4$) |
| **31** | 961 | 498 | **488** *(New Record)* | **50.78%** | Asymmetric | $8 \times 8$ Z3 Coordinate Sweep |
| **32** | 1024 | 531 | **521** *(New Record)* | **50.88%** | Asymmetric | $8 \times 8$ Z3 Coordinate Sweep |

---

## 🖼️ Gallery of Discovered Solutions

Below are the visual representations of our verified high-density connected still life solutions. Notice how the inner cores form a dense periodic pattern of $2 \times 2$ blocks connected by stable $3$-cell bridges, while dead cells are efficiently concentrated at the corners and boundaries to prevent birth outside the grid.

| $n = 17$ (149 cells, 51.56%) | $n = 19$ (185 cells, 51.25%) | $n = 20$ (207 cells, 51.75%) |
| :---: | :---: | :---: |
| ![n=17](figures/Figure_1.png) | ![n=19](figures/Figure_2.png) | ![n=20](figures/Figure_3.png) |
| **$n = 21$ (226 cells, 51.25%)** | **$n = 31$ (488 cells, 50.78%)** | **$n = 32$ (521 cells, 50.88%)** |
| ![n=21](figures/Figure_4.png) | ![n=31](figures/Figure_5.png) | ![n=32](figures/Figure_6.png) |

---

## 🛠️ Solver Suite Architecture

The repository provides several solver variants under the `solvers/` directory, reflecting our shift from unconstrained global search to targeted local reconstruction.

```
solvers/
├── solver_001.py              # Baseline Simulated Annealing (soft constraints)
├── solver_002.py              # Exact Z3 solver with lazy connectivity clause generation
├── solver_exhaustive_boundary.py# SMT solver targeting boundaries & edge rings
├── solver_local_sweep.py      # Z3 coordinate-wise sliding window sweep (W=6/W=8)
├── solver_symmetric_repair.py # Diagonal symmetry reflection & diagonal seam SMT repair
├── solver_hybrid_vlns.py      # Alternating blocks, rings, and sector masks
└── solver_greedy_grow.py      # Z3-free greedy 3x3 local repair heuristic
```

### 1. Simulated Annealing Baseline (`solver_001.py`)
Attempts to maximize density using stochastic mutation and simulated annealing. Due to the high-density constraints and global connectivity requirements, the state space has massive energy barriers. Any random cell flip almost immediately disconnects or destabilizes the grid, leading to a high rejection rate. This solver acts as a baseline to demonstrate the necessity of exact methods.

### 2. Exact SMT Z3 Solver with Lazy Connectivity (`solver_002.py`)
Models still-life rules as boolean constraints. Traditional connectivity encodings in SAT (like flow-based spanning trees or distance labels) lead to a combinatorial explosion of clauses. We bypassed this by implementing **Lazy Clause Generation**:
1. Run Z3 on the stability and shape constraints alone.
2. If Z3 returns a solution, perform a fast Breadth-First Search (BFS) to find connected components.
3. If disconnected, add a custom **subtour elimination constraint** (forcing at least one boundary cell of the disconnected components to connect) and resolve.
This exact method guarantees mathematical optimality but times out ($>600\text{s}$) for grids $n \ge 21$.

### 3. SMT-Driven Very Large Neighborhood Search (VLNS)
To optimize large grids ($n \ge 31$), we freeze the majority of a high-density candidate grid and optimize a small, active subregion (mask) using the Z3 solver. We implement several **Mask Families** (visualized below):

* **Rectangular Sliding Window**: Moves an active window (e.g., $6 \times 6$ to $10 \times 10$) across the grid coordinate-by-coordinate.
* **Random Multi-Block**: Activates multiple non-overlapping blocks across the grid simultaneously.
* **Ring VLNS**: Optimizes concentric rings (width 1 or 2) to smooth out boundary seams.
* **Sector VLNS**: Focuses on quadrants, bands, or diagonal wedges.
* **Hybrid VLNS**: Alternates dynamically between block, ring, and sector masks.

![Mask Schematic](figures/fig4_mask_diagram.png)

### 4. Coordinate-wise Local Sweep (`solver_local_sweep.py`)
Sweeps a $6 \times 6$ or $8 \times 8$ active window coordinate-by-coordinate. Because a $6 \times 6$ window has only 36 active variables, Z3 solves each subproblem *instantly* (under 0.1 seconds), providing a mathematically rigorous local optimization tool with zero random noise. For $n \in \{17, 21, 31, 32\}$, the coordinate sweeps converged cleanly with no improvements, providing a **mathematical proof of local optimality** under all possible $6 \times 6$ and $8 \times 8$ subproblem mutations.

---

## 📊 Search Trajectory & Performance Analysis

### 1. Search Progression
As shown in the progression plot below, transitioning from direct stochastic optimization to warm-started SMT boundary sweeps and randomized multi-mask VLNS allowed us to break through density plateaus, driving all grid sizes into the $50\%+$ density zone.

![Search Progression](figures/fig1_density_progression.png)

### 2. Z3 Solve Times & Outcomes
Evaluating the performance of the various mask configurations reveals why local sweeps are so effective. In the scatter plot below, SAT outcomes (where Z3 successfully found a dense improvement) are highlighted alongside UNSAT/Timeout outcomes. Active windows of size $6 \times 6$ or $8 \times 8$ solve in milliseconds, while larger wedge and quadrant sectors take significantly longer.

![Solve Times](figures/fig3_mask_scatter.png)

---

## 🛠️ Verification & Correctness

To ensure absolute correctness, every discovered layout is validated against an immutable verifier script (`verify.py`). The verifier checks:
1. **Grid Shape**: Confirms the configuration fits within the $n \times n$ grid bounds.
2. **Survival**: Confirms all live cells have exactly 2 or 3 live neighbors.
3. **No-Birth**: Confirms no dead cells (including the imaginary 1-cell exterior ring) have exactly 3 live neighbors.
4. **Connectivity**: Performs a BFS to verify that all live cells form a single 8-connected component.

To run the verification on any solution:
```bash
python verify.py --grid solutions/best_n19.json
```
Example Output:
```
VALID: n=19, live_cells=185, density=51.25%
```

To run a self-test of the verifier:
```bash
python verify.py --selftest
```

---

## 🚀 Getting Started & Usage

### Prerequisites
- Python 3.8 or higher
- NumPy & Matplotlib
- Z3 Solver for Python

Install the dependencies via pip:
```bash
pip install z3-solver numpy matplotlib
```

### Running the Visualizer
To interactively view Conway's Game of Life steps on the discovered still lifes, use `visualize.py`:
```bash
python visualize.py
```
This script will list all available JSON solutions in `solutions/` and prompt you for an index. It will then display the static grid and verify that it remains stable over time.

### Executing Local SMT Sweeps
To run coordinate-wise sweeps to search for local improvements on a given candidate configuration:
```bash
python solvers/solver_local_sweep.py --run_id run_test --n 19 --prev_json solutions/best_n19.json --window_size 8 --step 2 --timeout 15
```

### Regenerating Publication Figures
If you make changes to the results log or want to update the plots:
```bash
python plots.py
```
This will regenerate all figures in the `figures/` directory.

---

## 📚 References
1. **Chu, G. & Stuckey, P. J.** (2012). *Maximum-Density Still Life*. Artificial Intelligence Journal (AIJ).
2. **Elkies, N.** (1998). *The Maximum Density of a Still Life in Conway's Game of Life*. arXiv:math/9803227.
