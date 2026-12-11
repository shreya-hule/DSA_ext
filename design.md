# Algorithm Design Document — Case Study No. 40
**Problem:** Algorithm Selection for Mixed Workloads (Adaptive Sorting)

## 1. Problem Definition
- **Input:** A sequence $A$ of $n \ge 0$ comparable elements (primarily integers; floats supported).
- **Output:** A new sorted list $B$ in non-decreasing order plus `Metrics` (strategy, fallback status, decision/execution time, comparison/write counts).
- **Constraints & Assumptions:** Elements support `<=`; input $A$ is not mutated; profiling must stay $O(1)$ on tiny arrays and $O(n)$ otherwise; Counting Sort memory is capped at `span <= 500,000`.

## 2. Correctness Invariants
1. **Length Preservation:** `len(B) == len(A)`
2. **Multiset Preservation:** `Counter(B) == Counter(A)`
3. **Sorted Order:** `B[i] <= B[i + 1]` for all `0 <= i < n - 1`
4. **Oracle Equivalence:** `adaptive_sort(A)[0] == sorted(A)` regardless of which strategy or fallback executes.

## 3. Pseudocode

```text
FUNCTION AdaptiveSort(A):
    IF length(A) <= 1: RETURN copy(A)

    IF length(A) <= 32:
        RETURN InsertionSort(A, budget=None)

    disorder <- SampleDisorderRatio(A, max_samples=64)
    all_ints, min_v, max_v <- ExactIntBoundsScan(A)

    IF disorder <= 0.05:
        out, ok <- InsertionSort(A, budget=8 * length(A))
        IF ok: RETURN out
        // Misleading signal: fall through to guaranteed path

    IF all_ints AND (max_v - min_v + 1) <= min(500000, max(2 * length(A), 10000)):
        RETURN CountingSort(A, min_v, max_v)

    RETURN MergeSort(A)
```

## 4. Complexity Summary

| Algorithm | Best | Average | Worst | Aux Space |
| :--- | :--- | :--- | :--- | :--- |
| **Merge Sort (Baseline)** | $\Theta(n \log n)$ | $\Theta(n \log n)$ | $\Theta(n \log n)$ | $O(n)$ |
| **QuickSort Last-Pivot (Fragile)** | $\Theta(n \log n)$ | $\Theta(n \log n)$ | $\Theta(n^2)$ | $O(\log n)$–$O(n)$ |
| **Budgeted Insertion Sort** | $\Theta(n)$ | $O(n)$ before abort | $O(n)$ cap + fallback | $O(n)$ copy |
| **Counting Sort** | $\Theta(n + k)$ | $\Theta(n + k)$ | $\Theta(n + k)$ | $O(n + k)$ |
| **Adaptive Sort (Overall)** | $\Theta(n)$ | $O(n)$–$O(n \log n)$ | **$O(n \log n)$** | $O(n + k)$ bounded |
