"""Workload profiler and adaptive sorting selector with fallback safety."""

from dataclasses import dataclass
import time
from typing import Optional, Sequence, Tuple, TypeVar

from algorithms import Metrics, counting_sort, insertion_sort, merge_sort

T = TypeVar("T")

TINY_THRESHOLD = 32
SAMPLE_CAP = 64
DISORDER_THRESHOLD = 0.05
SHIFT_BUDGET_FACTOR = 8
MAX_COUNTING_SPAN = 500_000
MIN_COUNTING_SPAN_FLOOR = 10_000


@dataclass(frozen=True)
class WorkloadProfile:
    """Lightweight structural summary extracted before choosing a sort strategy."""

    n: int
    fast_tiny: bool = False
    disorder_ratio: float = 1.0
    all_ints: bool = False
    min_val: Optional[int] = None
    max_val: Optional[int] = None
    span: Optional[int] = None


def profile_workload(arr: Sequence[T]) -> WorkloadProfile:
    """Inspect input size, sampled disorder (O(1)), and exact integer bounds (O(n))."""
    if arr is None:
        raise ValueError("Input sequence must not be None.")

    n = len(arr)
    if n <= TINY_THRESHOLD:
        return WorkloadProfile(n=n, fast_tiny=True)

    # Sample up to 64 evenly spaced elements to estimate disorder in O(1) time.
    sample_count = min(n, SAMPLE_CAP)
    step = max(1, (n - 1) // (sample_count - 1))
    inversions = pairs = 0
    prev = arr[0]
    for idx in range(step, n, step):
        curr = arr[idx]
        pairs += 1
        if prev > curr:
            inversions += 1
        prev = curr
    disorder_ratio = inversions / pairs if pairs > 0 else 0.0

    # Verify integer types and exact min/max across all items so outliers cannot blow up memory.
    all_ints = True
    min_v = max_v = None
    if type(arr[0]) is not int:
        all_ints = False
    else:
        min_v = max_v = arr[0]
        for x in arr:
            if type(x) is not int:
                all_ints = False
                min_v = max_v = None
                break
            if x < min_v:
                min_v = x
            elif x > max_v:
                max_v = x

    span = (max_v - min_v + 1) if (all_ints and min_v is not None and max_v is not None) else None
    return WorkloadProfile(
        n=n,
        fast_tiny=False,
        disorder_ratio=disorder_ratio,
        all_ints=all_ints,
        min_val=min_v,
        max_val=max_v,
        span=span,
    )


def adaptive_sort(arr: Sequence[T], record_ops: bool = False) -> Tuple[list[T], Metrics]:
    """Profile `arr`, pick the best sorting strategy, and guard against misleading signals."""
    if arr is None:
        raise ValueError("Input sequence must not be None.")

    metrics = Metrics()
    op_sink = metrics if record_ops else None

    t0 = time.perf_counter_ns()
    if len(arr) <= 1:
        metrics.strategy = "trivial"
        metrics.decision_ns = time.perf_counter_ns() - t0
        t1 = time.perf_counter_ns()
        out = list(arr)
        metrics.exec_ns = time.perf_counter_ns() - t1
        return out, metrics

    profile = profile_workload(arr)
    metrics.decision_ns = time.perf_counter_ns() - t0

    t_exec = time.perf_counter_ns()

    if profile.fast_tiny:
        metrics.strategy = "insertion"
        out, _ = insertion_sort(arr, metrics=op_sink)
        metrics.exec_ns = time.perf_counter_ns() - t_exec
        return out, metrics

    if profile.disorder_ratio <= DISORDER_THRESHOLD:
        out, ok = insertion_sort(arr, shift_budget=SHIFT_BUDGET_FACTOR * profile.n, metrics=op_sink)
        if ok:
            metrics.strategy = "insertion_budgeted"
            metrics.exec_ns = time.perf_counter_ns() - t_exec
            return out, metrics
        metrics.fallback_triggered = True

    span_limit = min(MAX_COUNTING_SPAN, max(2 * profile.n, MIN_COUNTING_SPAN_FLOOR))
    if profile.all_ints and profile.span is not None and profile.span <= span_limit:
        metrics.strategy = "counting"
        out = counting_sort(arr, profile.min_val, profile.max_val, metrics=op_sink)  # type: ignore[arg-type]
        metrics.exec_ns = time.perf_counter_ns() - t_exec
        return out, metrics

    metrics.strategy = "merge"
    out = merge_sort(arr, metrics=op_sink)
    metrics.exec_ns = time.perf_counter_ns() - t_exec
    return out, metrics
