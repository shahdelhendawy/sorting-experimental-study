# Beyond Asymptotic Comparisons: Branch-Avoidance, Cache Hierarchy, and Parallelism in Modern Sorting

**Team Name:** Pika  
**Team Members:**
1. Amira Mohamed Ibrahim
2. Eman Abdalrahman Alhemidy
3. Shahd Alhindawy Azb
4. Hagar Mahmoud Ahmed

---

## 1. Project Overview

Classical sorting complexity focuses on asymptotic comparison counts ($\Omega(n \log n)$), yet on modern superscalar x86-64 CPUs, wall-clock runtime is heavily governed by **pipeline branch mispredictions** and **CPU cache hierarchy misses** (L1d, L2, L3/LLC). This project presents a controlled, reproducible experimental algorithms study comparing classical textbook sorting implementations, GCC 15.2.0 `libstdc++` production baselines, literature-derived branch-avoiding and multi-pivot Quicksort variants, single-prepass 8-bit LSD Radix Sort, and OpenMP parallel sorting across input scales, key widths, synthetic and real-world distributions, and hardware cache boundaries.

## 2. Research Question

> *To what extent do branch-avoiding block partitioning (BlockQuicksort) and multi-pivot partitioning (Dual-Pivot Quicksort) improve empirical runtime over classical Hoare Quicksort, GCC's production `std::sort` (Introsort), and single-prepass 8-bit LSD Radix Sort across input scales ($2^{10}$ to $2^{23}$), key widths (32-bit vs. 64-bit), seven input distributions (synthetic and real-world dictionary keys), and OpenMP thread counts—and how do exact operation counts and CPU cache boundaries explain divergences from asymptotic comparison-count theory?*

## 3. Algorithms Implemented

- **Textbook Baselines (`include/sorting/textbook_quicksort.hpp`)**
  - `textbook_quicksort`: Hoare partitioning with median-of-three pivot selection, tail-call recursion on the larger subproblem, insertion-sort cutoff ($T = 16$), and $2\lfloor \log_2 n \rfloor + 2$ heapsort guard.
  - `textbook_mergesort`: Top-down merge sort with preallocated $n/2 + 1$ scratch buffer, already-sorted skip check, and insertion-sort cutoff ($T = 16$).
- **Standard Library Baselines (`GCC 15.2.0 libstdc++`)**
  - `std::sort`: Production Introsort.
  - `std::stable_sort`: Adaptive bottom-up merge sort.
  - `__gnu_parallel::sort`: Multi-Core STL (MCSTL) OpenMP parallel baseline.
- **Branch-Avoiding & Multi-Pivot Research Algorithms**
  - `block_quicksort` (`include/sorting/block_quicksort.hpp`): Edelkamp & Weiß (2016/2019) branch-avoiding partitioning with L1d-resident `uint16_t` offset buffers (`B = 128`), cyclic permutation swaps ($2m+1$ moves), Tukey ninther pivot selection, and a compile-time `Branchless` toggle for controlled ablation.
  - `dual_pivot_quicksort` (`include/sorting/dual_pivot_quicksort.hpp`): Yaroslavskiy / Wild-Nebel (2012) quintile two-pivot 3-way partitioning with Dutch National Flag equal-pivot fallback.
- **Non-Comparison Integer Sorting**
  - `radix_sort_lsd` (`include/sorting/radix_sort.hpp`): Single-prepass 8-bit (256-bucket) LSD Radix Sort with uniform-byte pass skipping.
- **Parallel Sorting (`include/sorting/parallel_sort.hpp`)**
  - `parallel_block_quicksort`: OpenMP task-parallel BlockQuicksort compared against `__gnu_parallel::sort` across 1, 2, and 4 hardware threads.

## 4. Experimental Methodology

- **Timing Hygiene:** Measured with `std::chrono::steady_clock` excluding all dataset generation, copying, and I/O. Warmup iterations (1–2) precede 7–9 paired repetitions per configuration using identical per-repetition seeds across all algorithms.
- **Software Operation Instrumentation:** Exact comparison counts and element move counts are collected in a separate non-timed pass via `Tracked<T>` (`include/sorting/common.hpp`) so timed binaries carry zero instrumentation overhead.
- **Workloads (`include/sorting/datasets.hpp`):**
  1. `uniform` (full-range `mt19937_64`)
  2. `nearly_sorted` (sorted + 1% random swaps)
  3. `reverse_sorted` (strictly descending)
  4. `organ_pipe` (ascending to $n/2$, descending thereafter)
  5. `few_unique` (16 distinct values)
  6. `zipfian` ($\alpha = 1.2$, support $K = 10{,}000$)
  7. `real_dict` (104,334 English words from `/usr/share/dict/american-english` packed big-endian into 64-bit / 32-bit prefix keys by `scripts/prepare_datasets.py`)
- **Statistical Analysis (`analysis/analyze_results.py`):** Medians, IQR, min/max, log-log power-law fits ($n \ge 2^{14}$), two-sided Wilcoxon signed-rank tests, and exact paired sign-flip randomization tests.

## 5. Repository Structure

```text
.
├── include/sorting/          # Modular C++20 header-only algorithm implementations & dataset generators
├── tests/                    # Exhaustive unit & fuzz correctness suite (test_correctness.cpp)
├── benchmarks/               # Timed C++20 benchmark runner (benchmark_runner.cpp)
├── scripts/                  # Dataset preparation & single-command reproduction script
├── datasets/                 # Generated binary dictionary prefix datasets & metadata
├── results/                  # Raw CSV experimental outputs and system_info.txt
├── analysis/                 # Statistical tests, table generator, and PyCairo figure generator
├── tables/                   # Aggregated CSV/JSON summaries and LaTeX table fragments
├── figures/                  # Publication-quality vector PDF and PNG figures
├── paper/                    # LIPIcs LaTeX source, bibliography, official LIPIcs class files
├── presentation/             # 16:9 PPTX and PDF presentation
├── AI_USAGE.md               # Transparent AI usage disclosure
└── LICENSE                   # MIT License
```

## 6. Requirements

- **C++ Compiler:** `g++` >= 13 (tested with `g++ 15.2.0`) supporting `-std=c++20 -O3 -march=native -fopenmp`
- **Build Tools:** `make`
- **Python:** `python3` >= 3.10 with `python3-cairo` and `PyGObject` (`PangoCairo`) for figure generation
- **Paper:** `pdflatex` + `bibtex` with a full TeX Live (needs `plainurl.bst`) or Overleaf. The official `lipics-v2021.cls` and its logo files are already in `paper/`.

## 7. Quick Reproduction (Single Command)

Run the entire pipeline (dataset generation, compilation, correctness tests, full benchmarks, statistical analysis, figures, and LaTeX tables) with the command below. **Warning:** this command regenerates datasets, cleans build outputs, and reruns all benchmarks; back up `results/*.csv`, `tables/`, and `figures/` before using it on an existing results archive:

```bash
bash scripts/reproduce_all.sh
```

## 8. Paper

The manuscript source is `paper/paper.tex` (official `lipics-v2021` class, bibliography in `paper/references.bib`, tables included from `tables/*.tex`, figures from `paper/figures/`). Build it with:

```bash
cd paper && pdflatex paper.tex && bibtex paper && pdflatex paper.tex && pdflatex paper.tex
```

Results were measured once on the machine recorded in `results/system_info.txt`; the paper reports no hardware PMU counters (none were collected).

## 9. Step-by-Step Build and Execution

1. **Prepare Real-World Dictionary Datasets:**
   ```bash
   python3 scripts/prepare_datasets.py
   ```
2. **Compile Binaries:**
   ```bash
   make all
   ```
3. **Run Correctness Tests (135 suites × 9 algorithms):**
   ```bash
   make test
   ```
4. **Run Benchmarks:**
   ```bash
   ./build/benchmark_runner all
   ```
   *(Individual modes: `scaling`, `distributions`, `ablations`, `parallel`, `op_counts`)*
5. **Reproduce Statistical Analysis, Figures, and Tables:**
   ```bash
   python3 analysis/analyze_results.py
   python3 analysis/generate_figures.py
   python3 analysis/generate_latex_tables.py
   ```
6. **Build the Paper:**
   ```bash
   cd paper && pdflatex paper.tex && bibtex paper && pdflatex paper.tex && pdflatex paper.tex
   ```

## 10. Project Team (Team Pika)

- **Amira Mohamed Ibrahim**
- **Eman Abdalrahman Alhemidy**
- **Shahd Alhindawy Azb**
- **Hagar Mahmoud Ahmed**
