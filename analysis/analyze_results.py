#!/usr/bin/env python3
"""Statistical analysis and table generation for Team Pika sorting benchmarks."""

import csv
import json
import math
import os
import random
from collections import defaultdict
from typing import Dict, List, Tuple

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RES_DIR = os.path.join(ROOT, "results")
TAB_DIR = os.path.join(ROOT, "tables")


def quantile(sorted_vals: List[float], q: float) -> float:
    n = len(sorted_vals)
    if n == 0:
        return 0.0
    if n == 1:
        return sorted_vals[0]
    pos = q * (n - 1)
    lo = int(math.floor(pos))
    hi = int(math.ceil(pos))
    frac = pos - lo
    return sorted_vals[lo] * (1.0 - frac) + sorted_vals[hi] * frac


def summarize(vals: List[float]) -> Dict[str, float]:
    s = sorted(vals)
    q1 = quantile(s, 0.25)
    med = quantile(s, 0.50)
    q3 = quantile(s, 0.75)
    mean = sum(s) / len(s)
    var = sum((x - mean) ** 2 for x in s) / max(1, len(s) - 1)
    return {
        "n_reps": len(s),
        "median": med,
        "iqr": q3 - q1,
        "q1": q1,
        "q3": q3,
        "min": s[0],
        "max": s[-1],
        "mean": mean,
        "std": math.sqrt(var),
    }


def wilcoxon_signed_rank(x: List[float], y: List[float]) -> Dict[str, float]:
    """Two-sided Wilcoxon signed-rank test (exact for m<=16, normal approx otherwise)."""
    diffs = [a - b for a, b in zip(x, y) if abs(a - b) > 1e-12]
    m = len(diffs)
    if m == 0:
        return {"m": 0, "W_plus": 0.0, "W_minus": 0.0, "p_value": 1.0, "method": "degenerate"}

    indexed = sorted([(abs(d), 1 if d > 0 else -1) for d in diffs], key=lambda t: t[0])
    ranks = [0.0] * m
    tie_adj = 0.0
    i = 0
    while i < m:
        j = i + 1
        while j < m and abs(indexed[j][0] - indexed[i][0]) <= 1e-12:
            j += 1
        avg_rank = 0.5 * ((i + 1) + j)
        for k in range(i, j):
            ranks[k] = avg_rank
        t_len = j - i
        if t_len > 1:
            tie_adj += t_len * (t_len * t_len - 1)
        i = j

    w_plus = sum(r for r, (_, sgn) in zip(ranks, indexed) if sgn > 0)
    w_minus = sum(r for r, (_, sgn) in zip(ranks, indexed) if sgn < 0)
    w_obs = min(w_plus, w_minus)

    has_ties = tie_adj > 0.0
    if m <= 16 and not has_ties:
        # Exact enumeration over 2^m sign assignments
        total = 1 << m
        extreme = 0
        for mask in range(total):
            wp = 0.0
            for idx in range(m):
                if (mask >> idx) & 1:
                    wp += ranks[idx]
            wm = m * (m + 1) / 2.0 - wp
            if min(wp, wm) <= w_obs + 1e-12:
                extreme += 1
        return {
            "m": m,
            "W_plus": w_plus,
            "W_minus": w_minus,
            "p_value": extreme / total,
            "method": "exact",
        }

    mean_w = m * (m + 1) / 4.0
    var_w = (m * (m + 1) * (2 * m + 1) - tie_adj / 2.0) / 24.0
    if var_w <= 0.0:
        return {"m": m, "W_plus": w_plus, "W_minus": w_minus, "p_value": 1.0, "method": "normal_zero_var"}
    z = (abs(w_obs - mean_w) - 0.5) / math.sqrt(var_w)
    z = max(0.0, z)
    p = math.erfc(z / math.sqrt(2.0))
    return {
        "m": m,
        "W_plus": w_plus,
        "W_minus": w_minus,
        "p_value": min(1.0, p),
        "method": "normal_approx",
    }


def paired_permutation_test(x: List[float], y: List[float], seed: int = 2026) -> Dict[str, float]:
    """Two-sided paired randomization test on mean difference (exact for n<=14)."""
    diffs = [a - b for a, b in zip(x, y)]
    n = len(diffs)
    if n == 0:
        return {"n": 0, "mean_diff": 0.0, "p_value": 1.0, "method": "empty"}
    obs = abs(sum(diffs) / n)
    if n <= 14:
        total = 1 << n
        ge_count = 0
        for mask in range(total):
            s = 0.0
            for i in range(n):
                s += diffs[i] if ((mask >> i) & 1) else -diffs[i]
            if abs(s / n) >= obs - 1e-12:
                ge_count += 1
        return {
            "n": n,
            "mean_diff": sum(diffs) / n,
            "p_value": ge_count / total,
            "method": f"exact_{total}",
        }
    rng = random.Random(seed)
    iters = 20000
    ge_count = 0
    for _ in range(iters):
        s = sum(d if rng.getrandbits(1) else -d for d in diffs)
        if abs(s / n) >= obs - 1e-12:
            ge_count += 1
    return {
        "n": n,
        "mean_diff": sum(diffs) / n,
        "p_value": (ge_count + 1) / (iters + 1),
        "method": f"mc_{iters}",
    }


def ols_fit(xs: List[float], ys: List[float]) -> Tuple[float, float, float]:
    """Return (slope, intercept, r2)."""
    n = len(xs)
    mx = sum(xs) / n
    my = sum(ys) / n
    sxx = sum((x - mx) ** 2 for x in xs)
    sxy = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    syy = sum((y - my) ** 2 for y in ys)
    slope = sxy / sxx if sxx > 0 else 0.0
    intercept = my - slope * mx
    r2 = (sxy * sxy) / (sxx * syy) if (sxx > 0 and syy > 0) else 1.0
    return slope, intercept, r2


def load_csv(filename: str) -> List[Dict[str, str]]:
    path = os.path.join(RES_DIR, filename)
    with open(path, "r", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def main() -> None:
    os.makedirs(TAB_DIR, exist_ok=True)
    all_metrics: Dict[str, object] = {}

    # 1. Scaling analysis
    scaling_rows = load_csv("scaling.csv")
    scaling_groups = defaultdict(list)
    for r in scaling_rows:
        key = (r["algorithm"], r["key_type"], int(r["n"]))
        scaling_groups[key].append((float(r["time_ms"]), float(r["ns_per_elem"])))

    scaling_summary = []
    # Reference median for std_sort and textbook_quicksort
    ref_med = {}
    for (alg, kt, n), pairs in scaling_groups.items():
        ref_med[(alg, kt, n)] = summarize([p[0] for p in pairs])["median"]

    for (alg, kt, n), pairs in sorted(scaling_groups.items(), key=lambda item: (item[0][1], item[0][0], item[0][2])):
        st_ms = summarize([p[0] for p in pairs])
        st_ns = summarize([p[1] for p in pairs])
        std_m = ref_med.get(("std_sort", kt, n), st_ms["median"])
        tb_m = ref_med.get(("textbook_quicksort", kt, n), st_ms["median"])
        scaling_summary.append({
            "algorithm": alg,
            "key_type": kt,
            "n": n,
            "median_ms": st_ms["median"],
            "iqr_ms": st_ms["iqr"],
            "min_ms": st_ms["min"],
            "max_ms": st_ms["max"],
            "median_ns_per_elem": st_ns["median"],
            "iqr_ns_per_elem": st_ns["iqr"],
            "throughput_mkeys_s": 1000.0 / st_ns["median"] if st_ns["median"] > 0 else 0.0,
            "speedup_vs_std_sort": std_m / st_ms["median"] if st_ms["median"] > 0 else 0.0,
            "speedup_vs_textbook_qs": tb_m / st_ms["median"] if st_ms["median"] > 0 else 0.0,
        })

    # Complexity fits for n >= 16384 (beyond L1d / small base case)
    complexity_fits = []
    algs = sorted({r["algorithm"] for r in scaling_summary})
    for kt in ["uint64", "uint32"]:
        for alg in algs:
            pts = [r for r in scaling_summary if r["key_type"] == kt and r["algorithm"] == alg and r["n"] >= 16384]
            pts.sort(key=lambda r: r["n"])
            log_n = [math.log2(r["n"]) for r in pts]
            log_t = [math.log2(r["median_ms"]) for r in pts]
            alpha, b0, r2_pow = ols_fit(log_n, log_t)

            nlogn = [r["n"] * math.log2(r["n"]) for r in pts]
            t_ns = [r["median_ms"] * 1e6 for r in pts]
            c_nlogn, c0_nlogn, r2_nlogn = ols_fit(nlogn, t_ns)

            lin_n = [float(r["n"]) for r in pts]
            c_lin, c0_lin, r2_lin = ols_fit(lin_n, t_ns)

            complexity_fits.append({
                "algorithm": alg,
                "key_type": kt,
                "power_law_exponent": alpha,
                "power_law_r2": r2_pow,
                "nlogn_slope_ns": c_nlogn,
                "nlogn_r2": r2_nlogn,
                "linear_slope_ns": c_lin,
                "linear_r2": r2_lin,
            })

    all_metrics["scaling_summary"] = scaling_summary
    all_metrics["complexity_fits"] = complexity_fits

    # 2. Distributions analysis
    dist_rows = load_csv("distributions.csv")
    dist_groups = defaultdict(list)
    dist_paired = defaultdict(dict)  # (key_type, dist, alg) -> {rep: time_ms}
    for r in dist_rows:
        alg, kt, dist, rep = r["algorithm"], r["key_type"], r["distribution"], int(r["rep"])
        t_ms = float(r["time_ms"])
        ns_el = float(r["ns_per_elem"])
        dist_groups[(alg, kt, dist)].append((t_ms, ns_el))
        dist_paired[(kt, dist, alg)][rep] = t_ms

    dist_ref = {}
    for (alg, kt, dist), pairs in dist_groups.items():
        dist_ref[(alg, kt, dist)] = summarize([p[0] for p in pairs])["median"]

    dist_summary = []
    for (alg, kt, dist), pairs in sorted(dist_groups.items(), key=lambda x: (x[0][1], x[0][2], x[0][0])):
        st_ms = summarize([p[0] for p in pairs])
        st_ns = summarize([p[1] for p in pairs])
        std_m = dist_ref[("std_sort", kt, dist)]
        dist_summary.append({
            "algorithm": alg,
            "key_type": kt,
            "distribution": dist,
            "n": 1048576,
            "median_ms": st_ms["median"],
            "iqr_ms": st_ms["iqr"],
            "median_ns_per_elem": st_ns["median"],
            "iqr_ns_per_elem": st_ns["iqr"],
            "speedup_vs_std_sort": std_m / st_ms["median"],
        })
    all_metrics["dist_summary"] = dist_summary

    # 3. Statistical tests (paired across reps per dist, AND paired across all 63 trials per key_type)
    stat_tests = []
    comparisons = [
        ("block_quicksort", "std_sort"),
        ("block_quicksort", "textbook_quicksort"),
        ("block_quicksort", "dual_pivot_quicksort"),
        ("dual_pivot_quicksort", "std_sort"),
        ("radix_sort_lsd", "block_quicksort"),
        ("radix_sort_lsd", "std_sort"),
    ]
    dists_order = ["uniform", "nearly_sorted", "reverse_sorted", "organ_pipe", "few_unique", "zipfian", "real_dict"]
    for kt in ["uint64", "uint32"]:
        for a1, a2 in comparisons:
            # Per-distribution exact 9-rep paired tests
            for dist in dists_order:
                p1 = dist_paired[(kt, dist, a1)]
                p2 = dist_paired[(kt, dist, a2)]
                reps = sorted(set(p1.keys()) & set(p2.keys()))
                x = [p1[r] for r in reps]
                y = [p2[r] for r in reps]
                w = wilcoxon_signed_rank(x, y)
                perm = paired_permutation_test(x, y)
                med_x = summarize(x)["median"]
                med_y = summarize(y)["median"]
                stat_tests.append({
                    "scope": dist,
                    "key_type": kt,
                    "alg_a": a1,
                    "alg_b": a2,
                    "n_pairs": len(reps),
                    "median_a_ms": med_x,
                    "median_b_ms": med_y,
                    "ratio_b_over_a": med_y / med_x if med_x > 0 else 0.0,
                    "wilcoxon_p": w["p_value"],
                    "wilcoxon_method": w["method"],
                    "perm_p": perm["p_value"],
                    "perm_method": perm["method"],
                })
            # Pooled across all 7 distributions (63 paired instances)
            x_all, y_all = [], []
            for dist in dists_order:
                p1 = dist_paired[(kt, dist, a1)]
                p2 = dist_paired[(kt, dist, a2)]
                for r in sorted(set(p1.keys()) & set(p2.keys())):
                    x_all.append(p1[r])
                    y_all.append(p2[r])
            w_all = wilcoxon_signed_rank(x_all, y_all)
            perm_all = paired_permutation_test(x_all, y_all)
            stat_tests.append({
                "scope": "ALL_7_DISTS",
                "key_type": kt,
                "alg_a": a1,
                "alg_b": a2,
                "n_pairs": len(x_all),
                "median_a_ms": summarize(x_all)["median"],
                "median_b_ms": summarize(y_all)["median"],
                "ratio_b_over_a": summarize(y_all)["median"] / summarize(x_all)["median"],
                "wilcoxon_p": w_all["p_value"],
                "wilcoxon_method": w_all["method"],
                "perm_p": perm_all["p_value"],
                "perm_method": perm_all["method"],
            })

    # 4. Ablations
    abl_block_rows = load_csv("ablation_blocksize.csv")
    abl_block_groups = defaultdict(list)
    abl_block_paired = defaultdict(dict)
    for r in abl_block_rows:
        alg, kt, n, b, rep = r["algorithm"], r["key_type"], int(r["n"]), int(r["param"]), int(r["rep"])
        abl_block_groups[(alg, kt, n, b)].append((float(r["time_ms"]), float(r["ns_per_elem"])))
        abl_block_paired[(kt, n, b, alg)][rep] = float(r["time_ms"])

    abl_block_summary = []
    for (alg, kt, n, b), pairs in sorted(abl_block_groups.items(), key=lambda x: (x[0][1], x[0][2], x[0][0], x[0][3])):
        st_ms = summarize([p[0] for p in pairs])
        st_ns = summarize([p[1] for p in pairs])
        abl_block_summary.append({
            "algorithm": alg,
            "key_type": kt,
            "n": n,
            "block_size": b,
            "median_ms": st_ms["median"],
            "iqr_ms": st_ms["iqr"],
            "median_ns_per_elem": st_ns["median"],
            "iqr_ns_per_elem": st_ns["iqr"],
        })

    # Branchless vs Branching paired statistical test at B=128
    for kt in ["uint64", "uint32"]:
        for n in [1048576, 4194304]:
            for b in [64, 128, 256]:
                p1 = abl_block_paired[(kt, n, b, "block_qs_branchless")]
                p2 = abl_block_paired[(kt, n, b, "block_qs_branching")]
                reps = sorted(set(p1.keys()) & set(p2.keys()))
                x = [p1[r] for r in reps]
                y = [p2[r] for r in reps]
                w = wilcoxon_signed_rank(x, y)
                perm = paired_permutation_test(x, y)
                stat_tests.append({
                    "scope": f"ablation_B{b}_n{n}",
                    "key_type": kt,
                    "alg_a": "block_qs_branchless",
                    "alg_b": "block_qs_branching",
                    "n_pairs": len(reps),
                    "median_a_ms": summarize(x)["median"],
                    "median_b_ms": summarize(y)["median"],
                    "ratio_b_over_a": summarize(y)["median"] / summarize(x)["median"],
                    "wilcoxon_p": w["p_value"],
                    "wilcoxon_method": w["method"],
                    "perm_p": perm["p_value"],
                    "perm_method": perm["method"],
                })

    abl_cut_rows = load_csv("ablation_cutoff.csv")
    abl_cut_groups = defaultdict(list)
    for r in abl_cut_rows:
        abl_cut_groups[(r["algorithm"], int(r["param"]))].append((float(r["time_ms"]), float(r["ns_per_elem"])))
    abl_cut_summary = []
    for (alg, cut), pairs in sorted(abl_cut_groups.items()):
        st_ms = summarize([p[0] for p in pairs])
        st_ns = summarize([p[1] for p in pairs])
        abl_cut_summary.append({
            "algorithm": alg,
            "cutoff": cut,
            "median_ms": st_ms["median"],
            "iqr_ms": st_ms["iqr"],
            "median_ns_per_elem": st_ns["median"],
        })

    # 5. Parallel scaling
    par_rows = load_csv("parallel_scaling.csv")
    par_groups = defaultdict(list)
    par_paired = defaultdict(dict)
    for r in par_rows:
        alg, dist, n, t, rep = r["algorithm"], r["distribution"], int(r["n"]), int(r["threads"]), int(r["rep"])
        par_groups[(alg, dist, n, t)].append((float(r["time_ms"]), float(r["ns_per_elem"])))
        par_paired[(dist, n, t, alg)][rep] = float(r["time_ms"])

    par_base_1t = {}
    for (alg, dist, n, t), pairs in par_groups.items():
        if t == 1:
            par_base_1t[(alg, dist, n)] = summarize([p[0] for p in pairs])["median"]

    par_summary = []
    for (alg, dist, n, t), pairs in sorted(par_groups.items(), key=lambda x: (x[0][1], x[0][2], x[0][0], x[0][3])):
        st_ms = summarize([p[0] for p in pairs])
        st_ns = summarize([p[1] for p in pairs])
        t1 = par_base_1t[(alg, dist, n)]
        speedup = t1 / st_ms["median"]
        efficiency = speedup / t
        par_summary.append({
            "algorithm": alg,
            "distribution": dist,
            "n": n,
            "threads": t,
            "median_ms": st_ms["median"],
            "iqr_ms": st_ms["iqr"],
            "median_ns_per_elem": st_ns["median"],
            "speedup": speedup,
            "parallel_efficiency": efficiency,
        })

    for dist in ["uniform", "zipfian"]:
        for n in [1048576, 4194304, 8388608]:
            p1 = par_paired[(dist, n, 4, "parallel_block_quicksort")]
            p2 = par_paired[(dist, n, 4, "gnu_parallel_sort")]
            reps = sorted(set(p1.keys()) & set(p2.keys()))
            x = [p1[r] for r in reps]
            y = [p2[r] for r in reps]
            w = wilcoxon_signed_rank(x, y)
            perm = paired_permutation_test(x, y)
            stat_tests.append({
                "scope": f"parallel_4t_{dist}_n{n}",
                "key_type": "uint64",
                "alg_a": "parallel_block_quicksort",
                "alg_b": "gnu_parallel_sort",
                "n_pairs": len(reps),
                "median_a_ms": summarize(x)["median"],
                "median_b_ms": summarize(y)["median"],
                "ratio_b_over_a": summarize(y)["median"] / summarize(x)["median"],
                "wilcoxon_p": w["p_value"],
                "wilcoxon_method": w["method"],
                "perm_p": perm["p_value"],
                "perm_method": perm["method"],
            })

    # 6. Op counts
    op_rows = load_csv("op_counts.csv")
    op_summary = []
    for r in op_rows:
        n = int(r["n"])
        cmps = int(r["comparisons"])
        moves = int(r["moves"])
        op_summary.append({
            "algorithm": r["algorithm"],
            "key_type": r["key_type"],
            "distribution": r["distribution"],
            "n": n,
            "comparisons": cmps,
            "moves": moves,
            "aux_bytes": int(r["aux_bytes"]),
            "cmps_per_nlog2n": cmps / (n * math.log2(n)),
            "moves_per_nlog2n": moves / (n * math.log2(n)),
        })

    all_metrics["ablation_blocksize"] = abl_block_summary
    all_metrics["ablation_cutoff"] = abl_cut_summary
    all_metrics["parallel_scaling"] = par_summary
    all_metrics["statistical_tests"] = stat_tests
    all_metrics["op_counts"] = op_summary

    # Write CSV & JSON tables
    def write_csv(name: str, rows: List[Dict]) -> None:
        if not rows:
            return
        with open(os.path.join(TAB_DIR, name), "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
            w.writeheader()
            w.writerows(rows)

    write_csv("summary_scaling.csv", scaling_summary)
    write_csv("complexity_fits.csv", complexity_fits)
    write_csv("summary_distributions.csv", dist_summary)
    write_csv("summary_ablation_blocksize.csv", abl_block_summary)
    write_csv("summary_ablation_cutoff.csv", abl_cut_summary)
    write_csv("summary_parallel.csv", par_summary)
    write_csv("statistical_tests.csv", stat_tests)
    write_csv("summary_op_counts.csv", op_summary)

    with open(os.path.join(TAB_DIR, "all_metrics.json"), "w", encoding="utf-8") as f:
        json.dump(all_metrics, f, indent=2)

    print("Statistical analysis complete. Summaries written to tables/")


if __name__ == "__main__":
    main()
