# Case Study No. 40: Algorithm Selection for Mixed Workloads

## Topic
**Adaptive Algorithms & Workload Profiling** (implemented using Adaptive Sorting in pure Python).

---

## Problem Statement
A service receives inputs with very different characteristics—tiny batches, nearly sorted streams, dense integer ranges, wide random values, and worst-case reversed sequences. No single fixed sorting algorithm is fastest across all of them. The goal is to inspect cheap input signals before sorting, choose the best strategy dynamically, and keep both correctness and worst-case runtime predictable even when signals are misleading.

---

## Project Structure

```text
DSA_ext/
├── README.md              # Overview, usage, and benchmark summary
├── design.md              # Formal specification, invariants, pseudocode, Big-O table
├── algorithms.py          # Baseline & candidate algorithms + Metrics tracker
├── adaptive.py            # Workload profiler + adaptive_sort() selector
├── test_sort.py           # Oracle, invariant, and 4 scenario stress tests
├── benchmark.py           # Reproducible benchmark runner & SVG chart generator
└── results/
    ├── benchmark_results.csv
    ├── runtime_comparison.svg
    └── overhead_breakdown.svg
```

---

## Concepts Used
* **Workload Profiling (`profile_workload`):**
  * **Tiny Fast-Path ($O(1)$):** Skips full scans when $n \le 32$.
  * **Strided Disorder Sampling ($O(1)$):** Samples up to `64` evenly spaced points to estimate how sorted the array is.
  * **Exact Integer Range Check ($O(n)$):** Scans `type(x) is int` and exact `min`/`max` bounds so a single unsampled outlier cannot trigger unsafe memory allocation.
* **Adaptive Routing & Fallback Guardrail (`adaptive_sort`):**
  * Uses a **shift budget (`8 * n`)** inside `insertion_sort`. If a misleading sample tricks the selector into picking Insertion Sort on disordered data, it aborts early and falls back to `merge_sort` instead of degrading to $O(n^2)$.
* **Oracle & Invariant Verification:** Checks length preservation, multiset (`Counter`) equality, non-decreasing order, and agreement with Python's built-in `sorted()`.

---

## Algorithms Compared

| Algorithm | Role | Time Complexity (Best / Avg / Worst) | Aux Space |
| :--- | :--- | :--- | :--- |
| **Merge Sort** (`merge_sort`) | Predictable Baseline | $\Theta(n \log n) / \Theta(n \log n) / \Theta(n \log n)$ | $O(n)$ |
| **QuickSort Last-Pivot** (`quicksort_last_pivot`) | Fragile Baseline | $\Theta(n \log n) / \Theta(n \log n) / \Theta(n^2)$ | $O(\log n)$–$O(n)$ |
| **Insertion Sort** (`insertion_sort`) | Tiny & Nearly-Sorted Candidate | $\Theta(n) / \Theta(n^2) / \Theta(n^2)$ *(capped at $O(n)$ with budget)* | $O(n)$ copy |
| **Counting Sort** (`counting_sort`) | Bounded-Integer Candidate | $\Theta(n + k) / \Theta(n + k) / \Theta(n + k)$ | $O(n + k)$ |
| **Adaptive Sort** (`adaptive_sort`) | Primary Adaptive Solution | $\Theta(n)$ best / **$O(n \log n)$ guaranteed worst** | $O(n + k)$ bounded |

---

## How to Run

Run from the repository root (`DSA_ext/`):

```bash
# Run all 6 unit, oracle, and scenario stress tests
python3 -m unittest test_sort.py -v

# Run benchmarks across all sizes/workloads and regenerate results/
python3 benchmark.py
```

*(Tip: pass `-B` to `python3` if you want to run without creating `__pycache__`.)*

---

## Benchmark Results and Key Takeaways

Measured on Python 3.15.2 (`5` timed repeats + `1` warmup, seed `2026`). At `n = 10,000` (from [benchmark_results.csv](results/benchmark_results.csv)):

| Workload | Chosen Strategy | Fallback | Adaptive (ms) | Decision Overhead | Baseline MergeSort (ms) | Speedup | Status |
| :--- | :--- | :--- | ---: | ---: | ---: | ---: | :--- |
| `nearly_sorted` | `insertion_budgeted` | `False` | `0.6080` | `26.85%` | `5.7720` | **9.49x** | PASS |
| `dense_small_range` | `counting` | `False` | `0.5208` | `26.18%` | `7.1055` | **13.64x** | PASS |
| `random_wide` | `merge` | `False` | `7.5449` | `2.02%` | `7.4820` | **0.99x** | PASS |
| `reverse_wide` | `merge` | `False` | `5.7674` | `2.36%` | `5.4773` | **0.95x** | PASS |
| `misleading_signal` | `merge` | `True` | `9.1717` | `1.62%` | `5.9637` | **0.65x** | PASS |

**Key Takeaways:**
1. **Major gains on structured workloads:** Adaptive Sort achieves **9.49x** speedup on `nearly_sorted` (`20,194` vs `211,767` ops) and **13.64x** on `dense_small_range` (`20,000` vs `263,571` ops) by taking linear-time paths.
2. **Negligible overhead on general inputs:** On `random_wide` and `reverse_wide`, profiling adds only **~2.0%–2.4%** overhead while avoiding `quicksort_last_pivot`'s $O(n^2)$ blowup (at `n = 2,000`, QuickSort takes `38.65 ms` and `2,001,000` ops on `reverse_wide` vs `0.87 ms` for Adaptive).
3. **Misleading signals stay bounded:** When stride sampling is fooled by `misleading_signal`, the `8 * n` shift budget aborts Insertion Sort early and falls back to Merge Sort—incurring a bounded ~`1.54x` penalty (`0.65x`) instead of quadratic failure.
4. **Honest tiny-input caveat:** At `n = 16`, Insertion Sort wins on `nearly_sorted` (**2.08x**) and `random_wide` (**1.22x**), while Merge Sort is slightly faster on `reverse_wide` (`0.0030 ms` vs `0.0049 ms`).

Visualizations are saved in [runtime_comparison.svg](results/runtime_comparison.svg) and [overhead_breakdown.svg](results/overhead_breakdown.svg).

---

## Final Verdict
**Adaptive algorithm selection with a budgeted fallback guardrail is strongly recommended for mixed workloads** where nearly sorted or bounded-range inputs occur regularly. It delivers **9x–14x speedups** on favorable distributions, adds **~2% overhead** on random data, and preserves a strict **$O(n \log n)$ worst-case guarantee** under adversarial or misleading inputs. If a workload is strictly uniform random wide data, a single fixed $O(n \log n)$ sort remains simpler with zero decision cost.
