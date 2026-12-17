#!/usr/bin/env python3
"""Publication-quality vector PDF and high-DPI PNG figure generator using PyCairo."""

import json
import math
import os
from typing import Dict, List, Tuple

import cairo

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TAB_DIR = os.path.join(ROOT, "tables")
FIG_DIR = os.path.join(ROOT, "figures")
PAPER_FIG_DIR = os.path.join(ROOT, "paper", "figures")

# Okabe-Ito colorblind-safe palette
ALG_STYLE = {
    "textbook_quicksort":   ((0.80, 0.47, 0.65), "Textbook Quicksort", [4, 2]),
    "textbook_mergesort":   ((0.55, 0.55, 0.55), "Textbook Mergesort", [2, 2]),
    "std_sort":             ((0.00, 0.45, 0.70), "std::sort (Introsort)", []),
    "std_stable_sort":      ((0.35, 0.70, 0.90), "std::stable_sort", [6, 2]),
    "dual_pivot_quicksort": ((0.90, 0.62, 0.00), "Dual-Pivot Quicksort", []),
    "block_quicksort":      ((0.84, 0.37, 0.00), "BlockQuicksort (B=128)", []),
    "radix_sort_lsd":       ((0.00, 0.62, 0.45), "LSD Radix Sort (8-bit)", []),
}

ALG_ORDER = [
    "textbook_quicksort",
    "textbook_mergesort",
    "std_stable_sort",
    "std_sort",
    "dual_pivot_quicksort",
    "block_quicksort",
    "radix_sort_lsd",
]


def draw_text(ctx: cairo.Context, text: str, x: float, y: float, size: float = 11.0,
              bold: bool = False, align: str = "left", valign: str = "baseline",
              color: Tuple[float, float, float] = (0.12, 0.12, 0.14), angle: float = 0.0) -> None:
    ctx.save()
    ctx.select_font_face("DejaVu Sans", cairo.FONT_SLANT_NORMAL,
                         cairo.FONT_WEIGHT_BOLD if bold else cairo.FONT_WEIGHT_NORMAL)
    ctx.set_font_size(size)
    ctx.set_source_rgb(*color)
    ext = ctx.text_extents(text)
    ctx.translate(x, y)
    if angle != 0.0:
        ctx.rotate(angle)
    dx = 0.0
    if align == "center":
        dx = -ext.width / 2.0 - ext.x_bearing
    elif align == "right":
        dx = -ext.width - ext.x_bearing
    dy = 0.0
    if valign == "middle":
        dy = -ext.height / 2.0 - ext.y_bearing
    elif valign == "top":
        dy = -ext.y_bearing
    ctx.move_to(dx, dy)
    ctx.show_text(text)
    ctx.restore()


def save_dual_surface(draw_fn, name: str, width: int, height: int, scale: float = 2.5) -> None:
    os.makedirs(FIG_DIR, exist_ok=True)
    os.makedirs(PAPER_FIG_DIR, exist_ok=True)

    for out_dir in (FIG_DIR, PAPER_FIG_DIR):
        pdf_path = os.path.join(out_dir, f"{name}.pdf")
        surf_pdf = cairo.PDFSurface(pdf_path, width, height)
        ctx_pdf = cairo.Context(surf_pdf)
        draw_fn(ctx_pdf, width, height)
        surf_pdf.finish()

        png_path = os.path.join(out_dir, f"{name}.png")
        surf_png = cairo.ImageSurface(cairo.FORMAT_ARGB32, int(width * scale), int(height * scale))
        ctx_png = cairo.Context(surf_png)
        ctx_png.scale(scale, scale)
        draw_fn(ctx_png, width, height)
        surf_png.write_to_png(png_path)


def draw_legend(ctx: cairo.Context, items: List[Tuple[str, Tuple[float, float, float], List[int]]],
                x: float, y: float, cols: int = 4, col_w: float = 195.0, row_h: float = 18.0) -> None:
    for idx, (label, col, dash) in enumerate(items):
        r = idx // cols
        c = idx % cols
        lx = x + c * col_w
        ly = y + r * row_h
        ctx.save()
        ctx.set_source_rgb(*col)
        ctx.set_line_width(2.2)
        if dash:
            ctx.set_dash(dash)
        ctx.move_to(lx, ly)
        ctx.line_to(lx + 20, ly)
        ctx.stroke()
        ctx.set_dash([])
        ctx.arc(lx + 10, ly, 3.0, 0, 2 * math.pi)
        ctx.fill()
        ctx.restore()
        draw_text(ctx, label, lx + 26, ly, size=9.5, valign="middle")


def fig1_scaling_loglog(metrics: Dict) -> None:
    data = metrics["scaling_summary"]

    def draw(ctx: cairo.Context, w: float, h: float) -> None:
        ctx.set_source_rgb(1, 1, 1)
        ctx.paint()
        draw_text(ctx, "Runtime Scaling Across Input Sizes (Uniform Distribution, Log2-Log10)",
                  w / 2, 22, size=13.5, bold=True, align="center")

        panels = [("uint64", "64-bit Unsigned Integers (uint64_t)", 65, 425),
                  ("uint32", "32-bit Unsigned Integers (uint32_t)", 475, 835)]
        y0, y1 = 62, 345
        x_min, x_max = 10.0, 23.0  # log2(n)
        y_min, y_max = -2.3, 3.2   # log10(ms): ~0.005 ms to 1500 ms

        def map_x(lx: float, px0: float, px1: float) -> float:
            return px0 + (lx - x_min) / (x_max - x_min) * (px1 - px0)

        def map_y(ly: float) -> float:
            return y1 - (ly - y_min) / (y_max - y_min) * (y1 - y0)

        for kt, title, px0, px1 in panels:
            ctx.save()
            ctx.set_source_rgb(0.985, 0.988, 0.992)
            ctx.rectangle(px0, y0, px1 - px0, y1 - y0)
            ctx.fill()
            ctx.restore()

            # Grid
            for lx in range(10, 24, 2):
                gx = map_x(lx, px0, px1)
                ctx.set_source_rgb(0.88, 0.89, 0.92)
                ctx.set_line_width(0.8)
                ctx.move_to(gx, y0)
                ctx.line_to(gx, y1)
                ctx.stroke()
                draw_text(ctx, f"2^{lx}", gx, y1 + 14, size=8.5, align="center")

            for p10 in [-2, -1, 0, 1, 2, 3]:
                gy = map_y(p10)
                ctx.set_source_rgb(0.88, 0.89, 0.92)
                ctx.set_line_width(0.8)
                ctx.move_to(px0, gy)
                ctx.line_to(px1, gy)
                ctx.stroke()
                lbl = f"10^{p10}" if p10 < 0 or p10 >= 2 else str(10 ** p10)
                draw_text(ctx, lbl, px0 - 6, gy, size=8.5, align="right", valign="middle")

            # Frame
            ctx.set_source_rgb(0.25, 0.27, 0.30)
            ctx.set_line_width(1.1)
            ctx.rectangle(px0, y0, px1 - px0, y1 - y0)
            ctx.stroke()

            draw_text(ctx, title, (px0 + px1) / 2, y0 - 10, size=11, bold=True, align="center")
            draw_text(ctx, "Input Size n (log2 scale)", (px0 + px1) / 2, y1 + 30, size=10, align="center")
            if kt == "uint64":
                draw_text(ctx, "Median Runtime (ms, log10 scale)", 18, (y0 + y1) / 2, size=10, align="center", angle=-math.pi / 2)

            # Curves
            for alg in ALG_ORDER:
                col, _, dash = ALG_STYLE[alg]
                pts = [r for r in data if r["key_type"] == kt and r["algorithm"] == alg]
                pts.sort(key=lambda r: r["n"])
                if not pts:
                    continue
                ctx.save()
                ctx.set_source_rgb(*col)
                ctx.set_line_width(2.0)
                if dash:
                    ctx.set_dash(dash)
                for idx, r in enumerate(pts):
                    px = map_x(math.log2(r["n"]), px0, px1)
                    py = map_y(math.log10(max(1e-4, r["median_ms"])))
                    if idx == 0:
                        ctx.move_to(px, py)
                    else:
                        ctx.line_to(px, py)
                ctx.stroke()
                ctx.set_dash([])
                for r in pts:
                    px = map_x(math.log2(r["n"]), px0, px1)
                    py = map_y(math.log10(max(1e-4, r["median_ms"])))
                    ctx.arc(px, py, 2.4, 0, 2 * math.pi)
                    ctx.fill()
                ctx.restore()

        leg_items = [(ALG_STYLE[a][1], ALG_STYLE[a][0], ALG_STYLE[a][2]) for a in ALG_ORDER]
        draw_legend(ctx, leg_items, 65, 395, cols=4, col_w=195.0, row_h=18.0)

    save_dual_surface(draw, "fig1_scaling_loglog", 860, 440)


def fig2_normalized_cache(metrics: Dict) -> None:
    data = metrics["scaling_summary"]

    def draw(ctx: cairo.Context, w: float, h: float) -> None:
        ctx.set_source_rgb(1, 1, 1)
        ctx.paint()
        draw_text(ctx, "Normalized Runtime Work: ns / (n log2 n) vs. CPU Cache Hierarchy Boundaries",
                  w / 2, 22, size=13.0, bold=True, align="center")

        # L1d=32KiB, L2=256KiB, L3=4MiB
        panels = [
            ("uint64", "64-bit Keys (8 B/elem)", 65, 425, [(12, "L1d 32K"), (15, "L2 256K"), (19, "L3 4M")]),
            ("uint32", "32-bit Keys (4 B/elem)", 475, 835, [(13, "L1d 32K"), (16, "L2 256K"), (20, "L3 4M")]),
        ]
        y0, y1 = 62, 345
        x_min, x_max = 10.0, 23.0
        # Determine y_max cleanly from data
        max_norm = max(r["median_ns_per_elem"] / math.log2(r["n"]) for r in data if r["n"] >= 1024)
        y_min, y_max = 0.0, math.ceil(max_norm * 1.15 * 2) / 2.0

        def map_x(lx: float, px0: float, px1: float) -> float:
            return px0 + (lx - x_min) / (x_max - x_min) * (px1 - px0)

        def map_y(yv: float) -> float:
            return y1 - (yv - y_min) / (y_max - y_min) * (y1 - y0)

        for kt, title, px0, px1, caches in panels:
            ctx.set_source_rgb(0.985, 0.988, 0.992)
            ctx.rectangle(px0, y0, px1 - px0, y1 - y0)
            ctx.fill()

            # Horizontal grid
            step_y = 1.0 if y_max <= 8 else 2.0
            yv = 0.0
            while yv <= y_max + 1e-6:
                gy = map_y(yv)
                ctx.set_source_rgb(0.88, 0.89, 0.92)
                ctx.set_line_width(0.8)
                ctx.move_to(px0, gy)
                ctx.line_to(px1, gy)
                ctx.stroke()
                draw_text(ctx, f"{yv:.1f}", px0 - 6, gy, size=8.5, align="right", valign="middle")
                yv += step_y

            for lx in range(10, 24, 2):
                gx = map_x(lx, px0, px1)
                ctx.set_source_rgb(0.90, 0.91, 0.94)
                ctx.set_line_width(0.7)
                ctx.move_to(gx, y0)
                ctx.line_to(gx, y1)
                ctx.stroke()
                draw_text(ctx, f"2^{lx}", gx, y1 + 14, size=8.5, align="center")

            # Cache boundary vertical markers
            for cx, clabel in caches:
                gx = map_x(cx, px0, px1)
                ctx.save()
                ctx.set_source_rgb(0.70, 0.15, 0.15)
                ctx.set_line_width(1.1)
                ctx.set_dash([4, 3])
                ctx.move_to(gx, y0)
                ctx.line_to(gx, y1)
                ctx.stroke()
                ctx.restore()
                draw_text(ctx, clabel, gx + 3, y0 + 12, size=8.0, bold=True, color=(0.65, 0.12, 0.12))

            ctx.set_source_rgb(0.25, 0.27, 0.30)
            ctx.set_line_width(1.1)
            ctx.rectangle(px0, y0, px1 - px0, y1 - y0)
            ctx.stroke()

            draw_text(ctx, title, (px0 + px1) / 2, y0 - 10, size=11, bold=True, align="center")
            draw_text(ctx, "Input Size n (log2 scale)", (px0 + px1) / 2, y1 + 30, size=10, align="center")
            if kt == "uint64":
                draw_text(ctx, "ns / (n log2 n)", 18, (y0 + y1) / 2, size=10, align="center", angle=-math.pi / 2)

            for alg in ALG_ORDER:
                col, _, dash = ALG_STYLE[alg]
                pts = [r for r in data if r["key_type"] == kt and r["algorithm"] == alg]
                pts.sort(key=lambda r: r["n"])
                ctx.save()
                ctx.set_source_rgb(*col)
                ctx.set_line_width(2.0)
                if dash:
                    ctx.set_dash(dash)
                for idx, r in enumerate(pts):
                    px = map_x(math.log2(r["n"]), px0, px1)
                    val = r["median_ns_per_elem"] / math.log2(r["n"])
                    py = map_y(val)
                    if idx == 0:
                        ctx.move_to(px, py)
                    else:
                        ctx.line_to(px, py)
                ctx.stroke()
                ctx.set_dash([])
                for r in pts:
                    px = map_x(math.log2(r["n"]), px0, px1)
                    val = r["median_ns_per_elem"] / math.log2(r["n"])
                    py = map_y(val)
                    ctx.arc(px, py, 2.3, 0, 2 * math.pi)
                    ctx.fill()
                ctx.restore()

        leg_items = [(ALG_STYLE[a][1], ALG_STYLE[a][0], ALG_STYLE[a][2]) for a in ALG_ORDER]
        draw_legend(ctx, leg_items, 65, 395, cols=4, col_w=195.0, row_h=18.0)

    save_dual_surface(draw, "fig2_normalized_cache", 860, 440)


def fig3_distributions(metrics: Dict) -> None:
    data = [r for r in metrics["dist_summary"] if r["key_type"] == "uint64"]
    dists = ["uniform", "nearly_sorted", "reverse_sorted", "organ_pipe", "few_unique", "zipfian", "real_dict"]
    dist_labels = ["Uniform", "Nearly Sorted", "Reverse", "Organ-Pipe", "Few Unique", "Zipfian", "Real Dict"]
    algs = ["textbook_quicksort", "textbook_mergesort", "std_sort", "dual_pivot_quicksort", "block_quicksort", "radix_sort_lsd"]

    lookup = {(r["distribution"], r["algorithm"]): r["median_ns_per_elem"] for r in data}
    max_val = max(lookup[(d, a)] for d in dists for a in algs)

    def draw(ctx: cairo.Context, w: float, h: float) -> None:
        ctx.set_source_rgb(1, 1, 1)
        ctx.paint()
        draw_text(ctx, "Distribution Sensitivity at n = 1,048,576 (uint64_t, Median ns/element)",
                  w / 2, 22, size=13.5, bold=True, align="center")

        px0, px1, y0, y1 = 68, 845, 52, 335
        ctx.set_source_rgb(0.985, 0.988, 0.992)
        ctx.rectangle(px0, y0, px1 - px0, y1 - y0)
        ctx.fill()

        y_max = math.ceil(max_val / 10.0) * 10.0
        step = 10.0 if y_max <= 80 else 20.0
        yv = 0.0
        while yv <= y_max + 1e-6:
            gy = y1 - (yv / y_max) * (y1 - y0)
            ctx.set_source_rgb(0.88, 0.89, 0.92)
            ctx.set_line_width(0.8)
            ctx.move_to(px0, gy)
            ctx.line_to(px1, gy)
            ctx.stroke()
            draw_text(ctx, f"{int(yv)}", px0 - 6, gy, size=9.0, align="right", valign="middle")
            yv += step

        ctx.set_source_rgb(0.25, 0.27, 0.30)
        ctx.set_line_width(1.1)
        ctx.rectangle(px0, y0, px1 - px0, y1 - y0)
        ctx.stroke()
        draw_text(ctx, "Median Time per Element (ns)", 20, (y0 + y1) / 2, size=10.5, align="center", angle=-math.pi / 2)

        group_w = (px1 - px0) / len(dists)
        bar_w = (group_w * 0.80) / len(algs)
        for di, dist in enumerate(dists):
            gx0 = px0 + di * group_w + group_w * 0.10
            draw_text(ctx, dist_labels[di], px0 + (di + 0.5) * group_w, y1 + 16, size=9.5, bold=True, align="center")
            for ai, alg in enumerate(algs):
                val = lookup[(dist, alg)]
                bh = (val / y_max) * (y1 - y0)
                bx = gx0 + ai * bar_w
                by = y1 - bh
                col = ALG_STYLE[alg][0]
                ctx.set_source_rgb(*col)
                ctx.rectangle(bx, by, bar_w - 1.5, bh)
                ctx.fill()

        leg_items = [(ALG_STYLE[a][1], ALG_STYLE[a][0], []) for a in algs]
        draw_legend(ctx, leg_items, 68, 378, cols=3, col_w=255.0, row_h=19.0)

    save_dual_surface(draw, "fig3_distributions", 860, 425)


def fig4_ablations(metrics: Dict) -> None:
    blk = metrics["ablation_blocksize"]
    cut = metrics["ablation_cutoff"]

    def draw(ctx: cairo.Context, w: float, h: float) -> None:
        ctx.set_source_rgb(1, 1, 1)
        ctx.paint()
        draw_text(ctx, "Ablation Studies: Block Size & Branch Elimination (Left) and Base-Case Cutoff (Right)",
                  w / 2, 22, size=12.8, bold=True, align="center")

        # Left panel: BlockSize at n=4,194,304 (uint64)
        px0, px1, y0, y1 = 68, 420, 62, 330
        bsizes = [16, 32, 64, 128, 256, 512, 1024]
        pts_bl = [r for r in blk if r["key_type"] == "uint64" and r["n"] == 4194304 and r["algorithm"] == "block_qs_branchless"]
        pts_br = [r for r in blk if r["key_type"] == "uint64" and r["n"] == 4194304 and r["algorithm"] == "block_qs_branching"]
        pts_bl.sort(key=lambda r: r["block_size"])
        pts_br.sort(key=lambda r: r["block_size"])

        vals = [r["median_ns_per_elem"] for r in pts_bl + pts_br]
        ymin_l = math.floor(min(vals) * 0.90)
        ymax_l = math.ceil(max(vals) * 1.08)

        ctx.set_source_rgb(0.985, 0.988, 0.992)
        ctx.rectangle(px0, y0, px1 - px0, y1 - y0)
        ctx.fill()

        step_y = max(2.0, round((ymax_l - ymin_l) / 5.0))
        yv = ymin_l
        while yv <= ymax_l + 1e-6:
            gy = y1 - (yv - ymin_l) / (ymax_l - ymin_l) * (y1 - y0)
            ctx.set_source_rgb(0.88, 0.89, 0.92)
            ctx.set_line_width(0.8)
            ctx.move_to(px0, gy)
            ctx.line_to(px1, gy)
            ctx.stroke()
            draw_text(ctx, f"{yv:.0f}", px0 - 6, gy, size=8.5, align="right", valign="middle")
            yv += step_y

        for i, b in enumerate(bsizes):
            gx = px0 + (i + 0.5) / len(bsizes) * (px1 - px0)
            ctx.set_source_rgb(0.90, 0.91, 0.94)
            ctx.move_to(gx, y0)
            ctx.line_to(gx, y1)
            ctx.stroke()
            draw_text(ctx, str(b), gx, y1 + 14, size=8.5, align="center")

        ctx.set_source_rgb(0.25, 0.27, 0.30)
        ctx.rectangle(px0, y0, px1 - px0, y1 - y0)
        ctx.stroke()
        draw_text(ctx, "BlockSize B (n = 4,194,304, uint64_t)", (px0 + px1) / 2, y0 - 10, size=10.5, bold=True, align="center")
        draw_text(ctx, "Buffer Size B (elements)", (px0 + px1) / 2, y1 + 30, size=9.5, align="center")
        draw_text(ctx, "Median ns / element", 18, (y0 + y1) / 2, size=9.5, align="center", angle=-math.pi / 2)

        for pts, col, label in [
            (pts_br, (0.00, 0.45, 0.70), "Branching Partition"),
            (pts_bl, (0.84, 0.37, 0.00), "Branchless Partition"),
        ]:
            ctx.save()
            ctx.set_source_rgb(*col)
            ctx.set_line_width(2.2)
            for i, r in enumerate(pts):
                gx = px0 + (i + 0.5) / len(bsizes) * (px1 - px0)
                gy = y1 - (r["median_ns_per_elem"] - ymin_l) / (ymax_l - ymin_l) * (y1 - y0)
                if i == 0:
                    ctx.move_to(gx, gy)
                else:
                    ctx.line_to(gx, gy)
            ctx.stroke()
            for i, r in enumerate(pts):
                gx = px0 + (i + 0.5) / len(bsizes) * (px1 - px0)
                gy = y1 - (r["median_ns_per_elem"] - ymin_l) / (ymax_l - ymin_l) * (y1 - y0)
                ctx.arc(gx, gy, 3.2, 0, 2 * math.pi)
                ctx.fill()
            ctx.restore()

        draw_legend(ctx, [
            ("Branching Block Partition", (0.00, 0.45, 0.70), []),
            ("Branchless Block Partition", (0.84, 0.37, 0.00), []),
        ], px0, 382, cols=2, col_w=175.0)

        # Right panel: Insertion cutoff T at n=1,048,576
        rx0, rx1 = 485, 835
        cutoffs = [1, 8, 16, 24, 32, 48, 64]
        cut_algs = ["textbook_quicksort", "dual_pivot_quicksort", "block_quicksort"]
        vals_r = [r["median_ns_per_elem"] for r in cut]
        ymin_r = math.floor(min(vals_r) * 0.90)
        ymax_r = math.ceil(max(vals_r) * 1.06)

        ctx.set_source_rgb(0.985, 0.988, 0.992)
        ctx.rectangle(rx0, y0, rx1 - rx0, y1 - y0)
        ctx.fill()

        step_yr = max(2.0, round((ymax_r - ymin_r) / 5.0))
        yv = ymin_r
        while yv <= ymax_r + 1e-6:
            gy = y1 - (yv - ymin_r) / (ymax_r - ymin_r) * (y1 - y0)
            ctx.set_source_rgb(0.88, 0.89, 0.92)
            ctx.move_to(rx0, gy)
            ctx.line_to(rx1, gy)
            ctx.stroke()
            draw_text(ctx, f"{yv:.0f}", rx0 - 6, gy, size=8.5, align="right", valign="middle")
            yv += step_yr

        for i, cval in enumerate(cutoffs):
            gx = rx0 + (i + 0.5) / len(cutoffs) * (rx1 - rx0)
            ctx.set_source_rgb(0.90, 0.91, 0.94)
            ctx.move_to(gx, y0)
            ctx.line_to(gx, y1)
            ctx.stroke()
            draw_text(ctx, str(cval), gx, y1 + 14, size=8.5, align="center")

        ctx.set_source_rgb(0.25, 0.27, 0.30)
        ctx.rectangle(rx0, y0, rx1 - rx0, y1 - y0)
        ctx.stroke()
        draw_text(ctx, "Insertion Cutoff T (n = 1,048,576, uint64_t)", (rx0 + rx1) / 2, y0 - 10, size=10.5, bold=True, align="center")
        draw_text(ctx, "Insertion-Sort Threshold T", (rx0 + rx1) / 2, y1 + 30, size=9.5, align="center")

        for alg in cut_algs:
            col, label, dash = ALG_STYLE[alg]
            pts = [r for r in cut if r["algorithm"] == alg]
            pts.sort(key=lambda r: r["cutoff"])
            ctx.save()
            ctx.set_source_rgb(*col)
            ctx.set_line_width(2.2)
            if dash:
                ctx.set_dash(dash)
            for i, r in enumerate(pts):
                gx = rx0 + (i + 0.5) / len(cutoffs) * (rx1 - rx0)
                gy = y1 - (r["median_ns_per_elem"] - ymin_r) / (ymax_r - ymin_r) * (y1 - y0)
                if i == 0:
                    ctx.move_to(gx, gy)
                else:
                    ctx.line_to(gx, gy)
            ctx.stroke()
            ctx.set_dash([])
            for i, r in enumerate(pts):
                gx = rx0 + (i + 0.5) / len(cutoffs) * (rx1 - rx0)
                gy = y1 - (r["median_ns_per_elem"] - ymin_r) / (ymax_r - ymin_r) * (y1 - y0)
                ctx.arc(gx, gy, 3.0, 0, 2 * math.pi)
                ctx.fill()
            ctx.restore()

        draw_legend(ctx, [(ALG_STYLE[a][1], ALG_STYLE[a][0], ALG_STYLE[a][2]) for a in cut_algs],
                    rx0 - 20, 382, cols=2, col_w=190.0, row_h=18.0)

    save_dual_surface(draw, "fig4_ablations", 860, 425)


def fig5_ops_vs_runtime(metrics: Dict) -> None:
    ops = [r for r in metrics["op_counts"] if r["key_type"] == "uint64" and r["distribution"] == "uniform" and r["n"] == 1048576]
    times = {r["algorithm"]: r["median_ns_per_elem"]
             for r in metrics["dist_summary"] if r["key_type"] == "uint64" and r["distribution"] == "uniform"}
    comp_algs = [r for r in ops if r["algorithm"] != "radix_sort_lsd"]

    def draw(ctx: cairo.Context, w: float, h: float) -> None:
        ctx.set_source_rgb(1, 1, 1)
        ctx.paint()
        draw_text(ctx, "Theory vs. Practice: Operation Counts vs. Actual Runtime (n = 1,048,576, uint64_t Uniform)",
                  w / 2, 22, size=12.8, bold=True, align="center")

        px0, px1, y0, y1 = 68, 395, 62, 330
        rx0, rx1 = 535, 840

        max_c = max(r["cmps_per_nlog2n"] for r in comp_algs) * 1.15
        max_m = max(r["moves_per_nlog2n"] for r in ops) * 1.15
        max_t = max(times.values()) * 1.15

        # Left panel: Comparisons / (n log2 n) vs ns/elem
        ctx.set_source_rgb(0.985, 0.988, 0.992)
        ctx.rectangle(px0, y0, px1 - px0, y1 - y0)
        ctx.fill()
        ctx.set_source_rgb(0.25, 0.27, 0.30)
        ctx.rectangle(px0, y0, px1 - px0, y1 - y0)
        ctx.stroke()

        for v in [0.6, 0.8, 1.0, 1.2, 1.4]:
            if v <= max_c:
                gx = px0 + (v - 0.5) / (max_c - 0.5) * (px1 - px0)
                ctx.set_source_rgb(0.88, 0.89, 0.92)
                ctx.move_to(gx, y0)
                ctx.line_to(gx, y1)
                ctx.stroke()
                draw_text(ctx, f"{v:.1f}", gx, y1 + 14, size=8.5, align="center")

        for t in range(0, int(max_t) + 1, 20):
            gy = y1 - (t / max_t) * (y1 - y0)
            ctx.set_source_rgb(0.88, 0.89, 0.92)
            ctx.move_to(px0, gy)
            ctx.line_to(px1, gy)
            ctx.stroke()
            draw_text(ctx, str(t), px0 - 6, gy, size=8.5, align="right", valign="middle")

        draw_text(ctx, "Comparisons vs. Runtime", (px0 + px1) / 2, y0 - 10, size=10.5, bold=True, align="center")
        draw_text(ctx, "Comparisons / (n log2 n)", (px0 + px1) / 2, y1 + 30, size=9.5, align="center")
        draw_text(ctx, "Median ns / element", 20, (y0 + y1) / 2, size=9.5, align="center", angle=-math.pi / 2)

        label_offsets = {
            "std_stable_sort": (8, -2, "left"),
            "dual_pivot_quicksort": (0, -13, "center"),
            "textbook_mergesort": (-8, -5, "right"),
            "textbook_quicksort": (-8, 10, "right"),
            "std_sort": (8, 4, "left"),
            "block_quicksort": (8, 2, "left"),
        }
        for r in comp_algs:
            alg = r["algorithm"]
            col, label, _ = ALG_STYLE[alg]
            gx = px0 + (r["cmps_per_nlog2n"] - 0.5) / (max_c - 0.5) * (px1 - px0)
            gy = y1 - (times[alg] / max_t) * (y1 - y0)
            ctx.set_source_rgb(*col)
            ctx.arc(gx, gy, 5.5, 0, 2 * math.pi)
            ctx.fill()
            short = label.split(" (")[0]
            ox, oy, align = label_offsets.get(alg, (8, -2, "left"))
            draw_text(ctx, short, gx + ox, gy + oy, size=8.2, bold=True, color=col, align=align)

        # Right panel: Moves / (n log2 n) bar comparison
        ctx.set_source_rgb(0.985, 0.988, 0.992)
        ctx.rectangle(rx0, y0, rx1 - rx0, y1 - y0)
        ctx.fill()
        ctx.set_source_rgb(0.25, 0.27, 0.30)
        ctx.rectangle(rx0, y0, rx1 - rx0, y1 - y0)
        ctx.stroke()

        draw_text(ctx, "Data Moves / (n log2 n)", (rx0 + rx1) / 2, y0 - 10, size=10.5, bold=True, align="center")
        ordered = [r for a in ALG_ORDER for r in ops if r["algorithm"] == a]
        bh = (y1 - y0) * 0.72 / len(ordered)
        gap = (y1 - y0) / len(ordered)
        for idx, r in enumerate(ordered):
            alg = r["algorithm"]
            col, label, _ = ALG_STYLE[alg]
            by = y0 + idx * gap + (gap - bh) / 2
            bw = (r["moves_per_nlog2n"] / max_m) * (rx1 - rx0 - 45)
            ctx.set_source_rgb(*col)
            ctx.rectangle(rx0 + 2, by, bw, bh)
            ctx.fill()
            short = label.split(" (")[0]
            draw_text(ctx, short, rx0 - 4, by + bh / 2, size=8.2, align="right", valign="middle")
            draw_text(ctx, f"{r['moves_per_nlog2n']:.2f}", rx0 + bw + 6, by + bh / 2, size=8.2, valign="middle")

    save_dual_surface(draw, "fig5_ops_vs_runtime", 860, 390)


def fig6_parallel_scaling(metrics: Dict) -> None:
    par = metrics["parallel_scaling"]

    def draw(ctx: cairo.Context, w: float, h: float) -> None:
        ctx.set_source_rgb(1, 1, 1)
        ctx.paint()
        draw_text(ctx, "Multi-Core Scaling on Intel Core i7-6600U (2 Cores / 4 Hardware Threads, uint64_t)",
                  w / 2, 22, size=12.8, bold=True, align="center")

        panels = [
            ("uniform", "Uniform Distribution (n = 8,388,608)", 65, 425),
            ("zipfian", "Zipfian Skewed Distribution (n = 8,388,608)", 475, 835),
        ]
        y0, y1 = 62, 330
        threads_list = [1, 2, 4]

        for dist, title, px0, px1 in panels:
            ctx.set_source_rgb(0.985, 0.988, 0.992)
            ctx.rectangle(px0, y0, px1 - px0, y1 - y0)
            ctx.fill()

            y_max = 4.2
            for sv in [1.0, 2.0, 3.0, 4.0]:
                gy = y1 - (sv / y_max) * (y1 - y0)
                ctx.set_source_rgb(0.88, 0.89, 0.92)
                ctx.move_to(px0, gy)
                ctx.line_to(px1, gy)
                ctx.stroke()
                draw_text(ctx, f"{sv:.1f}x", px0 - 6, gy, size=8.5, align="right", valign="middle")

            for i, t in enumerate(threads_list):
                gx = px0 + (t - 1) / 3.0 * (px1 - px0 - 40) + 20
                ctx.set_source_rgb(0.90, 0.91, 0.94)
                ctx.move_to(gx, y0)
                ctx.line_to(gx, y1)
                ctx.stroke()
                draw_text(ctx, f"{t}T", gx, y1 + 14, size=9.0, bold=True, align="center")

            # Ideal speedup reference
            ctx.save()
            ctx.set_source_rgb(0.45, 0.45, 0.45)
            ctx.set_line_width(1.2)
            ctx.set_dash([5, 4])
            for i, t in enumerate(threads_list):
                gx = px0 + (t - 1) / 3.0 * (px1 - px0 - 40) + 20
                gy = y1 - (t / y_max) * (y1 - y0)
                if i == 0:
                    ctx.move_to(gx, gy)
                else:
                    ctx.line_to(gx, gy)
            ctx.stroke()
            ctx.restore()

            ctx.set_source_rgb(0.25, 0.27, 0.30)
            ctx.rectangle(px0, y0, px1 - px0, y1 - y0)
            ctx.stroke()
            draw_text(ctx, title, (px0 + px1) / 2, y0 - 10, size=10.5, bold=True, align="center")
            draw_text(ctx, "OpenMP Thread Count", (px0 + px1) / 2, y1 + 30, size=9.5, align="center")
            if dist == "uniform":
                draw_text(ctx, "Speedup vs. 1 Thread", 20, (y0 + y1) / 2, size=9.5, align="center", angle=-math.pi / 2)

            for alg, col, label in [
                ("parallel_block_quicksort", (0.84, 0.37, 0.00), "Parallel BlockQuicksort"),
                ("gnu_parallel_sort", (0.00, 0.45, 0.70), "__gnu_parallel::sort"),
            ]:
                pts = [r for r in par if r["distribution"] == dist and r["n"] == 8388608 and r["algorithm"] == alg]
                pts.sort(key=lambda r: r["threads"])
                ctx.save()
                ctx.set_source_rgb(*col)
                ctx.set_line_width(2.3)
                for i, r in enumerate(pts):
                    gx = px0 + (r["threads"] - 1) / 3.0 * (px1 - px0 - 40) + 20
                    gy = y1 - (r["speedup"] / y_max) * (y1 - y0)
                    if i == 0:
                        ctx.move_to(gx, gy)
                    else:
                        ctx.line_to(gx, gy)
                ctx.stroke()
                for r in pts:
                    gx = px0 + (r["threads"] - 1) / 3.0 * (px1 - px0 - 40) + 20
                    gy = y1 - (r["speedup"] / y_max) * (y1 - y0)
                    ctx.arc(gx, gy, 3.3, 0, 2 * math.pi)
                    ctx.fill()
                    if r["threads"] > 1:
                        dy = 12 if alg == "parallel_block_quicksort" else -8
                        draw_text(ctx, f"{r['speedup']:.2f}x", gx + 4, gy + dy, size=8.5, bold=True, color=col)
                ctx.restore()

        draw_legend(ctx, [
            ("Ideal Linear Speedup", (0.45, 0.45, 0.45), [5, 4]),
            ("Parallel BlockQuicksort (OpenMP)", (0.84, 0.37, 0.00), []),
            ("__gnu_parallel::sort (MCSTL)", (0.00, 0.45, 0.70), []),
        ], 150, 382, cols=3, col_w=220.0)

    save_dual_surface(draw, "fig6_parallel_scaling", 860, 415)


def main() -> None:
    with open(os.path.join(TAB_DIR, "all_metrics.json"), "r", encoding="utf-8") as f:
        metrics = json.load(f)

    fig1_scaling_loglog(metrics)
    fig2_normalized_cache(metrics)
    fig3_distributions(metrics)
    fig4_ablations(metrics)
    fig5_ops_vs_runtime(metrics)
    fig6_parallel_scaling(metrics)
    print("All 6 figures generated as PDF and PNG in figures/ and paper/figures/")


if __name__ == "__main__":
    main()
