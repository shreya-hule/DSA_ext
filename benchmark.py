"""Benchmark runner comparing Baseline MergeSort, Fragile QuickSort, and AdaptiveSort."""

import csv
from html import escape
from pathlib import Path
import random
import statistics
import time
import tracemalloc
from typing import Callable, Dict, List

from adaptive import adaptive_sort
from algorithms import Metrics, merge_sort, quicksort_last_pivot

SIZES = [16, 128, 512, 2000, 5000, 10000]
WORKLOADS = ["nearly_sorted", "dense_small_range", "random_wide", "reverse_wide", "misleading_signal"]
REPEATS = 5
SEED = 2026


def make_workload(workload: str, n: int, seed: int) -> List[int]:
    rng = random.Random(seed + n)
    if workload == "nearly_sorted":
        arr = list(range(n))
        for _ in range(max(1, n // 100) if n >= 2 else 0):
            i = rng.randrange(0, n - 1)
            arr[i], arr[i + 1] = arr[i + 1], arr[i]
        return arr
    if workload == "dense_small_range":
        return [rng.randint(0, 200) for _ in range(n)]
    if workload == "random_wide":
        return [rng.randint(0, 10_000_000) for _ in range(n)]
    if workload == "reverse_wide":
        return [(n - i) * 1000 for i in range(n)]
    if workload == "misleading_signal":
        step = max(1, (n - 1) // 63) if n > 1 else 1
        return [i if (i % step == 0) else (n - i) * 1000 for i in range(n)]
    raise ValueError(f"Unknown workload: {workload}")


def median_ms(fn: Callable[[], object]) -> List[float]:
    fn()  # Warmup
    out = []
    for _ in range(REPEATS):
        t0 = time.perf_counter_ns()
        fn()
        out.append((time.perf_counter_ns() - t0) / 1_000_000.0)
    return out


def peak_kib(fn: Callable[[], object]) -> float:
    tracemalloc.start()
    try:
        fn()
        _, peak = tracemalloc.get_traced_memory()
        return peak / 1024.0
    finally:
        tracemalloc.stop()


def write_scaling_svg(rows: List[Dict], path: Path) -> None:
    cols, pw, ph = 2, 420, 250
    grid_rows = (len(WORKLOADS) + 1) // cols
    w, h = 60 + cols * pw, 65 + grid_rows * ph + 30
    pl, pr, pt, pb = 58, 20, 40, 44
    plot_w, plot_h = pw - pl - pr, ph - pt - pb
    index = {(r["workload"], int(r["n"])): r for r in rows}

    svg = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">',
        '<rect width="100%" height="100%" fill="#ffffff"/>',
        f'<text x="{w // 2}" y="26" text-anchor="middle" font-family="Helvetica, Arial, sans-serif" font-size="17" font-weight="bold" fill="#111827">Adaptive Sort vs. Baseline MergeSort</text>',
        f'<g transform="translate({w // 2 - 140}, 40)">'
        '<line x1="0" y1="6" x2="24" y2="6" stroke="#2563eb" stroke-width="3"/>'
        '<text x="30" y="10" font-family="Helvetica, Arial, sans-serif" font-size="12">Adaptive Sort</text>'
        '<line x1="135" y1="6" x2="159" y2="6" stroke="#dc2626" stroke-width="3" stroke-dasharray="6,3"/>'
        '<text x="165" y="10" font-family="Helvetica, Arial, sans-serif" font-size="12">Baseline MergeSort</text></g>',
    ]

    for idx, wl in enumerate(WORKLOADS):
        ox, oy = 30 + (idx % cols) * pw, 62 + (idx // cols) * ph
        wl_rows = [index[(wl, n)] for n in SIZES]
        max_ms = max(max(float(r["adaptive_total_ms"]), float(r["merge_ms"])) for r in wl_rows) * 1.15
        max_ms = max(max_ms, 0.05)
        x0, y0 = pl, pt + plot_h

        svg.append(f'<g transform="translate({ox}, {oy})">')
        svg.append(f'<rect x="0" y="0" width="{pw - 10}" height="{ph - 10}" rx="6" fill="#f9fafb" stroke="#e5e7eb"/>')
        svg.append(f'<text x="{pw // 2}" y="22" text-anchor="middle" font-family="Helvetica, Arial, sans-serif" font-size="13" font-weight="bold">{escape(wl)}</text>')
        svg.append(f'<line x1="{x0}" y1="{pt}" x2="{x0}" y2="{y0}" stroke="#6b7280"/>')
        svg.append(f'<line x1="{x0}" y1="{y0}" x2="{x0 + plot_w}" y2="{y0}" stroke="#6b7280"/>')

        for frac in (0.0, 0.5, 1.0):
            yv = y0 - frac * plot_h
            svg.append(f'<line x1="{x0}" y1="{yv:.1f}" x2="{x0 + plot_w}" y2="{yv:.1f}" stroke="#e5e7eb"/>')
            svg.append(f'<text x="{x0 - 6}" y="{yv + 4:.1f}" text-anchor="end" font-family="Helvetica, Arial, sans-serif" font-size="10" fill="#4b5563">{max_ms * frac:.2f}</text>')

        pts_a, pts_m = [], []
        for i, r in enumerate(wl_rows):
            px = x0 + (i / max(1, len(wl_rows) - 1)) * plot_w
            py_a = y0 - (float(r["adaptive_total_ms"]) / max_ms) * plot_h
            py_m = y0 - (float(r["merge_ms"]) / max_ms) * plot_h
            pts_a.append(f"{px:.1f},{py_a:.1f}")
            pts_m.append(f"{px:.1f},{py_m:.1f}")
            svg.append(f'<text x="{px:.1f}" y="{y0 + 14}" text-anchor="middle" font-family="Helvetica, Arial, sans-serif" font-size="10" fill="#4b5563">{r["n"]}</text>')

        svg.append(f'<polyline fill="none" stroke="#dc2626" stroke-width="2" stroke-dasharray="6,3" points="{" ".join(pts_m)}"/>')
        svg.append(f'<polyline fill="none" stroke="#2563eb" stroke-width="2.4" points="{" ".join(pts_a)}"/>')
        svg.append(f'<text x="{x0 + plot_w // 2}" y="{ph - 16}" text-anchor="middle" font-family="Helvetica, Arial, sans-serif" font-size="10" fill="#4b5563">Input Size (n)</text>')
        svg.append(f'<text x="14" y="{pt + plot_h // 2}" text-anchor="middle" transform="rotate(-90 14 {pt + plot_h // 2})" font-family="Helvetica, Arial, sans-serif" font-size="10" fill="#4b5563">ms</text>')
        svg.append("</g>")

    svg.append("</svg>")
    path.write_text("\n".join(svg), encoding="utf-8")


def write_overhead_svg(rows: List[Dict], target_n: int, path: Path) -> None:
    subset = [r for r in rows if int(r["n"]) == target_n]
    w, h = 840, 380
    pl, pr, pt, pb = 70, 25, 65, 85
    plot_w, plot_h = w - pl - pr, h - pt - pb
    max_ms = max(max(float(r["adaptive_total_ms"]), float(r["merge_ms"])) for r in subset) * 1.15
    x0, y0 = pl, pt + plot_h

    svg = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">',
        '<rect width="100%" height="100%" fill="#ffffff"/>',
        f'<text x="{w // 2}" y="26" text-anchor="middle" font-family="Helvetica, Arial, sans-serif" font-size="17" font-weight="bold" fill="#111827">Decision Overhead vs. Execution Time (n = {target_n:,})</text>',
        f'<g transform="translate({w // 2 - 210}, 42)">'
        '<rect x="0" y="0" width="12" height="12" fill="#f59e0b"/><text x="18" y="10" font-family="Helvetica, Arial, sans-serif" font-size="11">Decision Overhead</text>'
        '<rect x="135" y="0" width="12" height="12" fill="#2563eb"/><text x="153" y="10" font-family="Helvetica, Arial, sans-serif" font-size="11">Adaptive Exec</text>'
        '<rect x="260" y="0" width="12" height="12" fill="#dc2626"/><text x="278" y="10" font-family="Helvetica, Arial, sans-serif" font-size="11">Baseline MergeSort</text></g>',
        f'<line x1="{x0}" y1="{pt}" x2="{x0}" y2="{y0}" stroke="#4b5563"/>',
        f'<line x1="{x0}" y1="{y0}" x2="{x0 + plot_w}" y2="{y0}" stroke="#4b5563"/>',
    ]

    for frac in (0.0, 0.25, 0.5, 0.75, 1.0):
        yv = y0 - frac * plot_h
        svg.append(f'<line x1="{x0}" y1="{yv:.1f}" x2="{x0 + plot_w}" y2="{yv:.1f}" stroke="#e5e7eb"/>')
        svg.append(f'<text x="{x0 - 8}" y="{yv + 4:.1f}" text-anchor="end" font-family="Helvetica, Arial, sans-serif" font-size="11" fill="#4b5563">{max_ms * frac:.2f}</text>')

    group_w = plot_w / len(subset)
    bar_w = min(40.0, group_w * 0.28)
    for i, r in enumerate(subset):
        gx = x0 + i * group_w + group_w / 2
        h_exec = (float(r["adaptive_exec_ms"]) / max_ms) * plot_h
        h_dec = (float(r["adaptive_decision_ms"]) / max_ms) * plot_h
        h_merge = (float(r["merge_ms"]) / max_ms) * plot_h
        svg.append(f'<rect x="{gx - bar_w - 3:.1f}" y="{y0 - h_exec:.1f}" width="{bar_w:.1f}" height="{h_exec:.1f}" fill="#2563eb"/>')
        svg.append(f'<rect x="{gx - bar_w - 3:.1f}" y="{y0 - h_exec - h_dec:.1f}" width="{bar_w:.1f}" height="{h_dec:.1f}" fill="#f59e0b"/>')
        svg.append(f'<rect x="{gx + 3:.1f}" y="{y0 - h_merge:.1f}" width="{bar_w:.1f}" height="{h_merge:.1f}" fill="#dc2626"/>')
        svg.append(f'<text x="{gx:.1f}" y="{y0 + 18}" text-anchor="middle" font-family="Helvetica, Arial, sans-serif" font-size="11">{escape(r["workload"])}</text>')
        svg.append(f'<text x="{gx:.1f}" y="{y0 + 34}" text-anchor="middle" font-family="Helvetica, Arial, sans-serif" font-size="10" fill="#6b7280">({escape(r["chosen_strategy"])})</text>')

    svg.append(f'<text x="20" y="{pt + plot_h // 2}" text-anchor="middle" transform="rotate(-90 20 {pt + plot_h // 2})" font-family="Helvetica, Arial, sans-serif" font-size="11" fill="#374151">Median Time (ms)</text>')
    svg.append("</svg>")
    path.write_text("\n".join(svg), encoding="utf-8")


def main() -> None:
    results_dir = Path(__file__).resolve().parent / "results"
    results_dir.mkdir(exist_ok=True)
    rows: List[Dict] = []

    for wl in WORKLOADS:
        for n in SIZES:
            data = make_workload(wl, n, SEED)
            expected = sorted(data)

            res_a, m_a = adaptive_sort(data, record_ops=False)
            res_m = merge_sort(data)
            ok = (res_a == expected) and (res_m == expected)

            dec_runs, exec_runs, tot_runs = [], [], []
            for _ in range(REPEATS):
                _, m_run = adaptive_sort(data, record_ops=False)
                dec_runs.append(m_run.decision_ns / 1_000_000.0)
                exec_runs.append(m_run.exec_ns / 1_000_000.0)
                tot_runs.append(m_run.total_ns / 1_000_000.0)

            merge_runs = median_ms(lambda: merge_sort(data))

            qs_ms, qs_ops = "N/A", "N/A"
            if n <= 2000:
                res_q = quicksort_last_pivot(data)
                ok = ok and (res_q == expected)
                qs_ms = f"{statistics.median(median_ms(lambda: quicksort_last_pivot(data))):.4f}"
                qm = Metrics()
                quicksort_last_pivot(data, metrics=qm)
                qs_ops = str(qm.total_ops)

            _, a_ops = adaptive_sort(data, record_ops=True)
            m_ops = Metrics()
            merge_sort(data, metrics=m_ops)

            med_dec = statistics.median(dec_runs)
            med_exec = statistics.median(exec_runs)
            med_tot = statistics.median(tot_runs)
            med_merge = statistics.median(merge_runs)

            rows.append({
                "workload": wl,
                "n": n,
                "chosen_strategy": m_a.strategy,
                "fallback": m_a.fallback_triggered,
                "adaptive_decision_ms": f"{med_dec:.4f}",
                "adaptive_exec_ms": f"{med_exec:.4f}",
                "adaptive_total_ms": f"{med_tot:.4f}",
                "overhead_pct": f"{(med_dec / med_tot * 100.0) if med_tot else 0.0:.2f}",
                "merge_ms": f"{med_merge:.4f}",
                "speedup": f"{(med_merge / med_tot) if med_tot else 0.0:.2f}",
                "quicksort_ms": qs_ms,
                "adaptive_ops": a_ops.total_ops,
                "merge_ops": m_ops.total_ops,
                "quicksort_ops": qs_ops,
                "adaptive_peak_kib": f"{peak_kib(lambda: adaptive_sort(data)):.1f}",
                "merge_peak_kib": f"{peak_kib(lambda: merge_sort(data)):.1f}",
                "status": "PASS" if ok else "FAIL",
            })

    csv_path = results_dir / "benchmark_results.csv"
    with csv_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)

    write_scaling_svg(rows, results_dir / "runtime_comparison.svg")
    write_overhead_svg(rows, max(SIZES), results_dir / "overhead_breakdown.svg")

    print(f"{'Workload':<18} {'Strategy':<19} {'Fallback':<9} {'Adapt(ms)':>10} {'Merge(ms)':>10} {'Speedup':>8} {'Status':>7}")
    print("-" * 86)
    for r in rows:
        if int(r["n"]) == max(SIZES):
            print(
                f"{r['workload']:<18} {r['chosen_strategy']:<19} {str(r['fallback']):<9} "
                f"{r['adaptive_total_ms']:>10} {r['merge_ms']:>10} {r['speedup'] + 'x':>8} {r['status']:>7}"
            )
    print(f"\nSaved CSV & SVG charts in {results_dir}")


if __name__ == "__main__":
    main()
