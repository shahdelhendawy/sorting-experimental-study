#!/usr/bin/env python3
"""Generate LaTeX table fragments directly from tables/all_metrics.json."""

import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TAB_DIR = os.path.join(ROOT, "tables")

SHORT_ALG = {
    "textbook_quicksort": "Textbook Quicksort",
    "textbook_mergesort": "Textbook Mergesort",
    "std_sort": "\\texttt{std::sort}",
    "std_stable_sort": "\\texttt{std::stable\\_sort}",
    "block_quicksort": "BlockQuicksort ($B{=}128$)",
    "dual_pivot_quicksort": "Dual-Pivot Quicksort",
    "radix_sort_lsd": "LSD Radix Sort (8-bit)",
    "parallel_block_quicksort": "Parallel BlockQuicksort",
    "gnu_parallel_sort": "\\texttt{\\_\\_gnu\\_parallel::sort}",
}

DIST_LABEL = {
    "uniform": "Uniform",
    "nearly_sorted": "Nearly Sorted",
    "reverse_sorted": "Reverse",
    "organ_pipe": "Organ-Pipe",
    "few_unique": "Few Unique",
    "zipfian": "Zipfian",
    "real_dict": "Real Dict",
}


def fmt_p(p: float) -> str:
    if p < 1e-4:
        return f"{p:.2e}"
    return f"{p:.4f}"


def main() -> None:
    with open(os.path.join(TAB_DIR, "all_metrics.json"), "r", encoding="utf-8") as f:
        m = json.load(f)

    # 1. Distribution summary table (uint64, n=2^20)
    dist_rows = [r for r in m["dist_summary"] if r["key_type"] == "uint64"]
    dists = ["uniform", "nearly_sorted", "reverse_sorted", "organ_pipe", "few_unique", "zipfian", "real_dict"]
    algs = ["textbook_quicksort", "textbook_mergesort", "std_stable_sort", "std_sort",
            "dual_pivot_quicksort", "block_quicksort", "radix_sort_lsd"]
    lookup = {(r["algorithm"], r["distribution"]): r for r in dist_rows}

    best_per_dist = {}
    for d in dists:
        best_per_dist[d] = min(lookup[(a, d)]["median_ms"] for a in algs)

    lines = [
        "\\begin{table}[t]",
        "\\centering",
        "\\caption{Median runtime in milliseconds (IQR in parentheses) across 7 input distributions for $n = 2^{20} = 1{,}048{,}576$ \\texttt{uint64\\_t} keys (9 paired repetitions). Best per distribution in \\textbf{bold}.}",
        "\\label{tab:distributions}",
        "\\scriptsize",
        "\\resizebox{\\columnwidth}{!}{\\begin{tabular}{lccccccc}",
        "\\toprule",
        "Algorithm & Uniform & Nearly Sorted & Reverse & Organ-Pipe & Few Unique & Zipfian & Real Dict \\\\",
        "\\midrule",
    ]
    for a in algs:
        cells = [SHORT_ALG[a]]
        for d in dists:
            r = lookup[(a, d)]
            val = f"{r['median_ms']:.1f} ({r['iqr_ms']:.1f})"
            if abs(r["median_ms"] - best_per_dist[d]) < 1e-9:
                val = "\\textbf{" + val + "}"
            cells.append(val)
        lines.append(" & ".join(cells) + " \\\\")
    lines += ["\\bottomrule", "\\end{tabular}}", "\\end{table}"]
    with open(os.path.join(TAB_DIR, "table_distributions.tex"), "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")

    # 2. Complexity fits & operation counts at n=2^20 Uniform uint64
    fits = {(r["algorithm"], r["key_type"]): r for r in m["complexity_fits"]}
    ops = {r["algorithm"]: r for r in m["op_counts"]
           if r["key_type"] == "uint64" and r["distribution"] == "uniform" and r["n"] == 1048576}
    lines = [
        "\\begin{table}[t]",
        "\\centering",
        "\\caption{Empirical scaling exponents ($n \\ge 2^{14}$), $R^2$ fits, and normalized operation counts at $n = 2^{20}$ (\\texttt{uint64\\_t} Uniform).}",
        "\\label{tab:complexity}",
        "\\small",
        "\\resizebox{\\columnwidth}{!}{\\begin{tabular}{lcccccc}",
        "\\toprule",
        "Algorithm & $\\hat{\\alpha}$ (Power) & $R^2_{\\text{pow}}$ & $C / (n\\log_2 n)$ & $M / (n\\log_2 n)$ & Aux Space \\\\",
        "\\midrule",
    ]
    for a in algs:
        ft = fits[(a, "uint64")]
        op = ops[a]
        aux_str = "0 B" if op["aux_bytes"] == 0 else (f"{op['aux_bytes']} B" if op["aux_bytes"] < 1024 else f"{op['aux_bytes'] / (1024*1024):.1f} MiB")
        lines.append(
            f"{SHORT_ALG[a]} & {ft['power_law_exponent']:.3f} & {ft['power_law_r2']:.4f} & "
            f"{op['cmps_per_nlog2n']:.3f} & {op['moves_per_nlog2n']:.3f} & {aux_str} \\\\"
        )
    lines += ["\\bottomrule", "\\end{tabular}}", "\\end{table}"]
    with open(os.path.join(TAB_DIR, "table_complexity.tex"), "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")

    # 3. Statistical significance table
    key_tests = [t for t in m["statistical_tests"]
                 if t["key_type"] == "uint64" and (t["scope"] in ("uniform", "ALL_7_DISTS", "real_dict") or t["scope"].startswith("ablation_B128_n4194304") or t["scope"].startswith("parallel_4t_uniform_n8388608"))]
    lines = [
        "\\begin{table}[t]",
        "\\centering",
        "\\caption{Paired statistical hypothesis tests (\\texttt{uint64\\_t}): Wilcoxon signed-rank and paired randomization (permutation) $p$-values.}",
        "\\label{tab:stats}",
        "\\scriptsize",
        "\\resizebox{\\columnwidth}{!}{\\begin{tabular}{llccccc}",
        "\\toprule",
        "Comparison ($A$ vs. $B$) & Scope & $N$ & Med $A$ (ms) & Med $B$ (ms) & Wilcoxon $p$ & Perm. $p$ \\\\",
        "\\midrule",
    ]
    for t in key_tests:
        a_lbl = SHORT_ALG.get(t["alg_a"], t["alg_a"].replace("_", "\\_"))
        b_lbl = SHORT_ALG.get(t["alg_b"], t["alg_b"].replace("_", "\\_"))
        sc_lbl = t["scope"].replace("_", "\\_")
        lines.append(
            f"{a_lbl} vs. {b_lbl} & {sc_lbl} & {t['n_pairs']} & "
            f"{t['median_a_ms']:.2f} & {t['median_b_ms']:.2f} & "
            f"{fmt_p(t['wilcoxon_p'])} & {fmt_p(t['perm_p'])} \\\\"
        )
    lines += ["\\bottomrule", "\\end{tabular}}", "\\end{table}"]
    with open(os.path.join(TAB_DIR, "table_stats.tex"), "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")

    # 4. Parallel scaling table
    par_rows = [r for r in m["parallel_scaling"] if r["n"] == 8388608]
    lines = [
        "\\begin{table}[t]",
        "\\centering",
        "\\caption{Parallel scaling at $n = 2^{23} = 8{,}388{,}608$ (\\texttt{uint64\\_t}) across 1, 2, and 4 OpenMP threads on 2 physical cores (4 SMT threads).}",
        "\\label{tab:parallel}",
        "\\small",
        "\\resizebox{\\columnwidth}{!}{\\begin{tabular}{llccccc}",
        "\\toprule",
        "Distribution & Algorithm & Threads & Median (ms) & IQR (ms) & Speedup & Efficiency \\\\",
        "\\midrule",
    ]
    for r in par_rows:
        lines.append(
            f"{DIST_LABEL[r['distribution']]} & {SHORT_ALG[r['algorithm']]} & {r['threads']} & "
            f"{r['median_ms']:.1f} & {r['iqr_ms']:.1f} & {r['speedup']:.2f}$\\times$ & {100.0*r['parallel_efficiency']:.1f}\\% \\\\"
        )
    lines += ["\\bottomrule", "\\end{tabular}}", "\\end{table}"]
    with open(os.path.join(TAB_DIR, "table_parallel.tex"), "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")

    print("LaTeX table fragments generated in tables/")


if __name__ == "__main__":
    main()
