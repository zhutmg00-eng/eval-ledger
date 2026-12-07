"""End-to-end tests for eval_ledger CLI, example suites, and HTML workbench generation."""

from __future__ import annotations

import json
import re
import tempfile
import unittest
from pathlib import Path

from eval_ledger.cli import main as cli_main
from eval_ledger.report import build_site

REPO_ROOT = Path(__file__).resolve().parents[1]


class TestCliAndSuites(unittest.TestCase):
    def test_cli_score_diff_and_audit_judge(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tdir = Path(tmp)
            score_out = tdir / "score.json"
            rc = cli_main([
                "score",
                "--cases", str(REPO_ROOT / "examples/monetization_governance/cases.jsonl"),
                "--outputs", str(REPO_ROOT / "examples/monetization_governance/runs/v3_calibrated_exemptions.jsonl"),
                "--format", "json",
                "--out", str(score_out),
            ])
            self.assertEqual(rc, 0)
            scored = json.loads(score_out.read_text(encoding="utf-8"))
            self.assertEqual(scored["summary"]["total_cases"], 36)
            self.assertGreater(scored["summary"]["pass_rate"], 0.9)
            self.assertGreater(len(scored["threshold_curve"]), 5)

            diff_html = tdir / "diff.html"
            rc2 = cli_main([
                "diff",
                "--cases", str(REPO_ROOT / "examples/monetization_governance/cases.jsonl"),
                "--base", str(REPO_ROOT / "examples/monetization_governance/runs/v1_prompt_only.jsonl"),
                "--cand", str(REPO_ROOT / "examples/monetization_governance/runs/v2_rule_plus_llm.jsonl"),
                "--format", "html",
                "--out", str(diff_html),
            ])
            self.assertEqual(rc2, 0)
            html_text = diff_html.read_text(encoding="utf-8")
            self.assertIn("eval-data", html_text)
            self.assertIn("MG-32", html_text)
            # Zero external CDN scripts or stylesheets
            self.assertIsNone(re.search(r'<script[^>]+src="https?://', html_text))
            self.assertIsNone(re.search(r'<link[^>]+href="https?://', html_text))

            judge_json = tdir / "judge.json"
            rc3 = cli_main([
                "audit-judge",
                "--annotations", str(REPO_ROOT / "examples/judge_calibration/judge_v1_loose.jsonl"),
                "--format", "json",
                "--out", str(judge_json),
            ])
            self.assertEqual(rc3, 0)
            jrep = json.loads(judge_json.read_text(encoding="utf-8"))
            self.assertEqual(jrep["total_items"], 30)
            self.assertGreater(jrep["length_bias_rho"], 0.8)

    def test_build_site_and_committed_summary_consistency(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            index_path, bundles = build_site(REPO_ROOT / "examples", Path(tmp))
            self.assertTrue(index_path.is_file())
            self.assertEqual(len(bundles), 3)
            ids = [b["id"] for b in bundles]
            self.assertEqual(ids, ["monetization_governance", "doc_qa_grounding", "judge_calibration"])

            # Verify committed docs/data/summary.json matches freshly computed output
            committed = REPO_ROOT / "docs" / "data" / "summary.json"
            if committed.is_file():
                committed_data = json.loads(committed.read_text(encoding="utf-8"))
                self.assertEqual(committed_data, {"suites": bundles})

    def test_readme_numbers_match_computed_suites(self) -> None:
        readme = (REPO_ROOT / "README.md").read_text(encoding="utf-8")
        summary = json.loads((REPO_ROOT / "docs" / "data" / "summary.json").read_text(encoding="utf-8"))
        by_id = {s["id"]: s for s in summary["suites"]}

        for run in by_id["monetization_governance"]["runs"]:
            self.assertIn(f"{run['pass_rate'] * 100:.1f}%", readme)
        for run in by_id["doc_qa_grounding"]["runs"]:
            self.assertIn(f"{run['pass_rate'] * 100:.1f}%", readme)
            self.assertIn(f"{run['check_rates']['citation_grounding'] * 100:.1f}%", readme)
        for judge in by_id["judge_calibration"]["judges"]:
            self.assertIn(f"{judge['quadratic_weighted_kappa']:.3f}", readme)


if __name__ == "__main__":
    unittest.main()
