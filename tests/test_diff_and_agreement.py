"""Unit tests for paired diff, McNemar/Bootstrap statistics, agreement, and runner."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from eval_ledger.agreement import cohen_kappa, evaluate_agreement, spearman_corr
from eval_ledger.checkers import evaluate_run
from eval_ledger.diff import bootstrap_delta_ci, compare_runs, exact_mcnemar_pvalue
from eval_ledger.markdown import (
    render_agreement_markdown,
    render_diff_markdown,
    render_summary_markdown,
)
from eval_ledger.runner import run_cases_to_jsonl
from eval_ledger.schema import EvalCase, JudgePair, ModelOutput


class TestDiffAndAgreement(unittest.TestCase):
    def test_mcnemar_and_bootstrap(self) -> None:
        self.assertEqual(exact_mcnemar_pvalue(0, 0), 1.0)
        # 8 fixed, 0 regressed -> 2 * (0.5^8) = 0.0078125
        self.assertAlmostEqual(exact_mcnemar_pvalue(8, 0), 0.007812, places=5)
        lo, hi = bootstrap_delta_ci([1.0, 1.0, 0.0, 0.0, 1.0], n_resamples=500, seed=7)
        self.assertLessEqual(lo, hi)
        self.assertGreaterEqual(lo, 0.0)

    def test_paired_diff_detects_fixes_and_regressions(self) -> None:
        cases = [
            EvalCase(case_id="C1", category="a", input_text="x", expected_label="hidden_ad"),
            EvalCase(case_id="C2", category="a", input_text="y", expected_label="compliant", is_negative_control=True),
            EvalCase(case_id="C3", category="b", input_text="z", expected_label="off_platform_diversion"),
        ]
        v1 = [
            ModelOutput(case_id="C1", version="v1", predicted_label="compliant"),
            ModelOutput(case_id="C2", version="v1", predicted_label="compliant"),
            ModelOutput(case_id="C3", version="v1", predicted_label="off_platform_diversion"),
        ]
        v2 = [
            ModelOutput(case_id="C1", version="v2", predicted_label="hidden_ad"),
            ModelOutput(case_id="C2", version="v2", predicted_label="hidden_ad"),  # regression!
            ModelOutput(case_id="C3", version="v2", predicted_label="off_platform_diversion"),
        ]
        diff = compare_runs(evaluate_run(cases, v1), evaluate_run(cases, v2), "v1", "v2")
        self.assertEqual(diff["counts"]["fixed"], 1)
        self.assertEqual(diff["counts"]["regressed"], 1)
        self.assertEqual(diff["fixed_ids"], ["C1"])
        self.assertEqual(diff["regressed_ids"], ["C2"])
        md = render_diff_markdown(diff)
        self.assertIn("v1 → v2", md)
        self.assertIn("C2", md)
        self.assertIn("v1", render_summary_markdown(diff["base_summary"]))

    def test_kappa_and_zero_variance_degeneration_guard(self) -> None:
        # Zero variance: all 5s -> must return (None, True), NOT 1.0
        k_deg, is_deg = cohen_kappa([5, 5, 5, 5], [5, 5, 5, 5], scale=(1, 2, 3, 4, 5))
        self.assertIsNone(k_deg)
        self.assertTrue(is_deg)

        # Perfect agreement with variance -> 1.0
        k_perf, is_deg2 = cohen_kappa([1, 2, 3, 4, 5], [1, 2, 3, 4, 5], scale=(1, 2, 3, 4, 5))
        self.assertEqual(k_perf, 1.0)
        self.assertFalse(is_deg2)

        # Spearman perfect rank
        self.assertAlmostEqual(spearman_corr([10, 20, 30, 40], [1, 2, 3, 4]), 1.0)

    def test_agreement_detects_verbosity_bias(self) -> None:
        pairs = [
            JudgePair(item_id=f"J{i}", category="qa", human_score=3, judge_score=3 + (1 if i >= 4 else 0), response_length=100 * i, judge_version="judge_v1")
            for i in range(1, 9)
        ]
        rep = evaluate_agreement(pairs)
        self.assertGreater(rep["mean_bias"], 0.35)
        self.assertGreater(rep["length_bias_rho"], 0.5)
        self.assertTrue(any("长度偏好" in w for w in rep["warnings"]))
        md = render_agreement_markdown(rep)
        self.assertIn("judge_v1", md)

    def test_runner_dry_run(self) -> None:
        cases = [EvalCase(case_id="D1", category="c", input_text="hello", expected_label="compliant")]
        with tempfile.TemporaryDirectory() as tmp:
            out = run_cases_to_jsonl(cases, "sys", Path(tmp) / "dry.jsonl", version="dry", dry_run=True)
            lines = out.read_text(encoding="utf-8").strip().splitlines()
            self.assertEqual(len(lines), 1)
            self.assertEqual(json.loads(lines[0])["case_id"], "D1")


if __name__ == "__main__":
    unittest.main()
