"""Unit, oracle, invariant, and scenario stress tests for Case Study No. 40."""

from collections import Counter
import random
import unittest

from adaptive import adaptive_sort, profile_workload
from algorithms import Metrics, counting_sort, insertion_sort, merge_sort, quicksort_last_pivot


class TestAdaptiveSort(unittest.TestCase):
    """Validates invariants, oracle equality, and all 4 scenario-specific checks."""

    def assert_invariants(self, original, result):
        self.assertEqual(len(result), len(original), "Length invariant violated")
        self.assertEqual(Counter(result), Counter(original), "Multiset invariant violated")
        for i in range(len(result) - 1):
            self.assertLessEqual(result[i], result[i + 1], f"Order invariant violated at {i}")
        self.assertEqual(result, sorted(original), "Oracle agreement violated")

    def test_hand_worked_and_invalid_inputs(self):
        cases = [[], [42], [2, 1], [3, 1, 2], [5, -2, 5, 0, -2], [7, 7, 7], [3.5, -1.2, 0.0]]
        for case in cases:
            snapshot = list(case)
            res, _ = adaptive_sort(case, record_ops=True)
            self.assert_invariants(case, res)
            self.assertEqual(case, snapshot)
            self.assert_invariants(case, merge_sort(case))
            self.assert_invariants(case, quicksort_last_pivot(case))
            ins_out, ok = insertion_sort(case)
            self.assertTrue(ok)
            self.assert_invariants(case, ins_out)
            if all(type(x) is int for x in case):
                self.assert_invariants(case, counting_sort(case))

        with self.assertRaises(ValueError):
            adaptive_sort(None)  # type: ignore[arg-type]

    def test_randomized_oracle_agreement(self):
        rng = random.Random(40)
        for _ in range(100):
            n = rng.randint(0, 300)
            mode = rng.choice(["wide_int", "narrow_int", "float", "nearly_sorted"])
            if mode == "wide_int":
                arr = [rng.randint(-100_000, 100_000) for _ in range(n)]
            elif mode == "narrow_int":
                arr = [rng.randint(-20, 20) for _ in range(n)]
            elif mode == "float":
                arr = [rng.uniform(-100.0, 100.0) for _ in range(n)]
            else:
                arr = list(range(n))
                for _ in range(max(1, n // 20)):
                    if n >= 2:
                        i, j = rng.sample(range(n), 2)
                        arr[i], arr[j] = arr[j], arr[i]
            res, _ = adaptive_sort(arr)
            self.assert_invariants(arr, res)

    def test_scenario_tiny_inputs(self):
        res0, m0 = adaptive_sort([])
        self.assertEqual((res0, m0.strategy), ([], "trivial"))
        for n in (2, 16, 32):
            arr = list(range(n, 0, -1))
            self.assertTrue(profile_workload(arr).fast_tiny)
            res, m = adaptive_sort(arr)
            self.assert_invariants(arr, res)
            self.assertEqual(m.strategy, "insertion")

    def test_scenario_misleading_signals(self):
        # 1. Sampled stride points are strictly ascending, interior is reversed/wide.
        n = 600
        step = max(1, (n - 1) // 63)
        deceptive = [i if (i % step == 0) else (n - i) * 1000 for i in range(n)]
        res, m = adaptive_sort(deceptive, record_ops=True)
        self.assert_invariants(deceptive, res)
        self.assertTrue(m.fallback_triggered)
        self.assertEqual(m.strategy, "merge")

        # 2. Single unsampled outlier must not trigger Counting Sort memory blowup.
        outlier_arr = [i % 10 for i in range(500)]
        outlier_arr[1] = 50_000_000
        outlier_arr.reverse()
        res_o, m_o = adaptive_sort(outlier_arr)
        self.assert_invariants(outlier_arr, res_o)
        self.assertEqual(m_o.strategy, "merge")

    def test_scenario_distribution_shifts(self):
        rng = random.Random(123)
        batches = [
            ([9, 3, 7, 1, 5], "insertion"),
            ([i if i != 10 else 11 for i in range(400)], "insertion_budgeted"),
            ([rng.randint(0, 50) for _ in range(400)], "counting"),
            ([rng.randint(0, 10_000_000) for _ in range(400)], "merge"),
            ([float(x) for x in range(400, 0, -1)], "merge"),
        ]
        for arr, expected_strategy in batches:
            res, m = adaptive_sort(arr)
            self.assert_invariants(arr, res)
            self.assertEqual(m.strategy, expected_strategy)

    def test_scenario_worst_case_inputs(self):
        worst = [float(300 - i) * 1.1 for i in range(300)]
        res_a, m_a = adaptive_sort(worst, record_ops=True)
        self.assert_invariants(worst, res_a)
        self.assertEqual(m_a.strategy, "merge")

        m_q = Metrics()
        res_q = quicksort_last_pivot(worst, metrics=m_q)
        self.assert_invariants(worst, res_q)
        self.assertGreater(m_q.comparisons, m_a.comparisons * 5)


if __name__ == "__main__":
    unittest.main()
