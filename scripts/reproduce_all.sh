#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

echo "[1/6] Preparing real-world dictionary datasets..."
python3 scripts/prepare_datasets.py

echo "[2/6] Building C++20 test suite and benchmark runner (-O3 -march=native -fopenmp)..."
make clean
make all

echo "[3/6] Running correctness verification suite..."
./build/test_correctness

echo "[4/6] Recording system hardware & software configuration..."
{
  echo "=== DATE ==="; date -Is
  echo "=== CPU ==="; lscpu
  echo "=== MEM ==="; free -h
  echo "=== OS ==="; cat /etc/os-release
  echo "=== COMPILER ==="; g++ --version
  echo "=== PYTHON ==="; python3 --version
} > results/system_info.txt

echo "[5/6] Executing full experimental benchmark suite..."
./build/benchmark_runner all

echo "[6/6] Running statistical analysis, figure generation, and LaTeX table generation..."
python3 analysis/analyze_results.py
python3 analysis/generate_figures.py
python3 analysis/generate_latex_tables.py

echo "Reproducibility workflow completed successfully."
