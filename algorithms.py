"""Baseline and candidate sorting algorithms with optional operation tracking."""

from dataclasses import dataclass
from typing import Optional, Sequence, Tuple, TypeVar

T = TypeVar("T")


@dataclass
class Metrics:
    """Tracks selected strategy, fallback state, operation counts, and timing."""

    strategy: str = ""
    fallback_triggered: bool = False
    comparisons: int = 0
    writes: int = 0
    decision_ns: int = 0
    exec_ns: int = 0

    @property
    def total_ns(self) -> int:
        return self.decision_ns + self.exec_ns

    @property
    def total_ops(self) -> int:
        return self.comparisons + self.writes


def _copy_valid(arr: Sequence[T]) -> list[T]:
    """Validate non-None input and return a shallow copy so inputs stay unchanged."""
    if arr is None:
        raise ValueError("Input sequence must not be None.")
    return list(arr)


def insertion_sort(
    arr: Sequence[T],
    shift_budget: Optional[int] = None,
    metrics: Optional[Metrics] = None,
) -> Tuple[list[T], bool]:
    """Sort a copy of `arr` with an optional shift cap to abort O(n^2) trajectories."""
    data = _copy_valid(arr)
    n = len(data)
    if n <= 1:
        return data, True

    shifts = comps = writes = 0
    for i in range(1, n):
        key = data[i]
        j = i - 1
        while j >= 0:
            comps += 1
            if data[j] > key:
                data[j + 1] = data[j]
                writes += 1
                shifts += 1
                j -= 1
                if shift_budget is not None and shifts > shift_budget:
                    if metrics is not None:
                        metrics.comparisons += comps
                        metrics.writes += writes
                    return data, False
            else:
                break
        data[j + 1] = key
        writes += 1

    if metrics is not None:
        metrics.comparisons += comps
        metrics.writes += writes
    return data, True


def merge_sort(arr: Sequence[T], metrics: Optional[Metrics] = None) -> list[T]:
    """Iterative bottom-up merge sort (predictable O(n log n) baseline)."""
    data = _copy_valid(arr)
    n = len(data)
    if n <= 1:
        return data

    src, dst = data, [data[0]] * n
    width = 1
    comps = writes = 0

    while width < n:
        for left in range(0, n, 2 * width):
            mid = min(left + width, n)
            right = min(left + 2 * width, n)
            i, j, k = left, mid, left
            while i < mid and j < right:
                comps += 1
                if src[i] <= src[j]:
                    dst[k] = src[i]
                    i += 1
                else:
                    dst[k] = src[j]
                    j += 1
                writes += 1
                k += 1
            while i < mid:
                dst[k] = src[i]
                i += 1
                k += 1
                writes += 1
            while j < right:
                dst[k] = src[j]
                j += 1
                k += 1
                writes += 1
        src, dst = dst, src
        width *= 2

    if metrics is not None:
        metrics.comparisons += comps
        metrics.writes += writes
    return list(src) if src is not data else data


def counting_sort(
    arr: Sequence[int],
    min_val: Optional[int] = None,
    max_val: Optional[int] = None,
    metrics: Optional[Metrics] = None,
) -> list[int]:
    """O(n + k) integer counting sort supporting negative keys."""
    data = _copy_valid(arr)
    n = len(data)
    if n <= 1:
        return data

    if min_val is None or max_val is None:
        min_val, max_val = min(data), max(data)

    counts = [0] * (max_val - min_val + 1)
    writes = 0
    for x in data:
        counts[x - min_val] += 1
        writes += 1

    out = [0] * n
    idx = 0
    for offset, freq in enumerate(counts):
        if freq:
            val = offset + min_val
            for _ in range(freq):
                out[idx] = val
                idx += 1
                writes += 1

    if metrics is not None:
        metrics.writes += writes
    return out


def quicksort_last_pivot(arr: Sequence[T], metrics: Optional[Metrics] = None) -> list[T]:
    """Iterative last-pivot QuickSort (fragile baseline showing O(n^2) worst case)."""
    data = _copy_valid(arr)
    n = len(data)
    if n <= 1:
        return data

    comps = writes = 0
    stack = [(0, n - 1)]
    while stack:
        low, high = stack.pop()
        if low >= high:
            continue
        pivot = data[high]
        i = low - 1
        for j in range(low, high):
            comps += 1
            if data[j] <= pivot:
                i += 1
                if i != j:
                    data[i], data[j] = data[j], data[i]
                    writes += 2
        p = i + 1
        if p != high:
            data[p], data[high] = data[high], data[p]
            writes += 2

        if (p - 1 - low) > (high - (p + 1)):
            if low < p - 1:
                stack.append((low, p - 1))
            if p + 1 < high:
                stack.append((p + 1, high))
        else:
            if p + 1 < high:
                stack.append((p + 1, high))
            if low < p - 1:
                stack.append((low, p - 1))

    if metrics is not None:
        metrics.comparisons += comps
        metrics.writes += writes
    return data
