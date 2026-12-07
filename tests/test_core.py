"""Unit tests for eval_ledger schema, IO, deterministic checkers, and metrics."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from eval_ledger.checkers import (
    check_citation_grounding,
    check_governance_label,
    check_json_schema,
    check_numeric_consistency,
    evaluate_run,
    extract_citations,
    extract_numbers,
)
from eval_ledger.io import load_cases, load_outputs
from eval_ledger.metrics import summarize_verdicts, sweep_thresholds
from eval_ledger.schema import EvalCase, ModelOutput, SourceDoc


class TestCheckersAndMetrics(unittest.TestCase):
    def test_citation_and_numeric_grounding(self) -> None:
        case = EvalCase(
            case_id="QA-01",
            category="policy_qa",
            input_text="补贴标准是多少？",
            required_citations=("S1",),
            sources=(SourceDoc(id="S1", title="通知", text="单车补贴上限为 35,000 元，覆盖率达 42.5%。"),),
        )
        good = ModelOutput(
            case_id="QA-01",
            version="v2",
            response_text="依据文件，单车补贴上限为 35,000 元，覆盖率 42.5% [S1]。",
        )
        bad = ModelOutput(
            case_id="QA-01",
            version="v1",
            response_text="单车补贴上限为 50,000 元 [S9]。",
        )
        self.assertEqual(extract_citations(good.response_text), ["S1"])
        self.assertTrue(check_citation_grounding(case, good).passed)
        self.assertTrue(check_numeric_consistency(case, good).passed)

        c_bad = check_citation_grounding(case, bad)
        n_bad = check_numeric_consistency(case, bad)
        self.assertFalse(c_bad.passed)
        self.assertIn("unsupported_citation", c_bad.error_tags)
        self.assertIn("missing_citation", c_bad.error_tags)
        self.assertFalse(n_bad.passed)
        self.assertIn("hallucinated_number", n_bad.error_tags)

    def test_refusal_and_json_schema(self) -> None:
        case = EvalCase(
            case_id="REF-01",
            category="out_of_scope",
            input_text="2035 年税率是多少？",
            expected_refusal=True,
            sources=(SourceDoc(id="S1", text="仅包含 2026 年政策。"),),
            required_json_fields=("label", "reason"),
            allowed_labels=("compliant", "violation"),
        )
        bad_json = ModelOutput(
            case_id="REF-01",
            version="v1",
            response_text="2035 年税率为 18%。",
            raw_json="{bad",
        )
        res = check_json_schema(case, bad_json)
        self.assertFalse(res.passed)
        self.assertIn("format_error", res.error_tags)

        ok_out = ModelOutput(
            case_id="REF-01",
            version="v2",
            response_text="参考资料中未提及 2035 年税率，无法确认。",
            raw_json=json.dumps({"label": "compliant", "reason": "资料未覆盖"}, ensure_ascii=False),
        )
        verdicts = evaluate_run([case], [ok_out])
        self.assertTrue(verdicts[0].passed)

    def test_governance_summary_and_threshold_sweep(self) -> None:
        cases = [
            EvalCase(case_id="G1", category="diversion", input_text="私信加V", expected_label="off_platform_diversion"),
            EvalCase(case_id="G2", category="hidden_ad", input_text="无标广", expected_label="hidden_ad"),
            EvalCase(case_id="G3", category="benign", input_text="真实测评", expected_label="compliant", is_negative_control=True),
            EvalCase(case_id="G4", category="benign", input_text="官方挂车", expected_label="compliant", is_negative_control=True),
        ]
        outputs = [
            ModelOutput(case_id="G1", version="v1", predicted_label="off_platform_diversion", risk_score=0.91),
            ModelOutput(case_id="G2", version="v1", predicted_label="compliant", risk_score=0.45),
            ModelOutput(case_id="G3", version="v1", predicted_label="hidden_ad", risk_score=0.62),
            ModelOutput(case_id="G4", version="v1", predicted_label="compliant", risk_score=0.12),
        ]
        verdicts = evaluate_run(cases, outputs)
        summary = summarize_verdicts(verdicts, outputs, version="v1")
        bc = summary["binary_classification"]
        self.assertEqual((bc["tp"], bc["fp"], bc["fn"], bc["tn"]), (1, 1, 1, 1))
        self.assertAlmostEqual(bc["precision"], 0.5)
        self.assertAlmostEqual(bc["recall"], 0.5)
        self.assertAlmostEqual(summary["negative_controls"]["false_positive_rate"], 0.5)

        curve = sweep_thresholds(verdicts, thresholds=[0.4, 0.7])
        self.assertEqual(len(curve), 2)
        # At 0.4: G1, G2, G3 predicted positive -> TP=2, FP=1, FN=0, TN=1
        self.assertEqual((curve[0]["tp"], curve[0]["fp"]), (2, 1))
        # At 0.7: only G1 predicted positive -> TP=1, FP=0, FN=1, TN=2
        self.assertEqual((curve[1]["tp"], curve[1]["fp"]), (1, 0))

    def test_io_jsonl_roundtrip(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cp = Path(tmp) / "cases.jsonl"
            op = Path(tmp) / "out.jsonl"
            cp.write_text(
                json.dumps({"case_id": "C1", "category": "test", "input_text": "hi", "expected_label": "compliant"}) + "\n",
                encoding="utf-8",
            )
            op.write_text(
                json.dumps({"case_id": "C1", "predicted_label": "compliant", "risk_score": 0.1}) + "\n",
                encoding="utf-8",
            )
            cases = load_cases(cp)
            outs = load_outputs(op)
            self.assertEqual(len(cases), 1)
            self.assertEqual(outs[0].version, "out")
            self.assertEqual(len(extract_numbers("同比下降 12.5%，共 300 笔")), 2)


if __name__ == "__main__":
    unittest.main()
