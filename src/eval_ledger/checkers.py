"""Deterministic verifiers for anti-hallucination, grounding, format, and governance."""

from __future__ import annotations

import json
import re
from typing import Iterable

from .schema import CaseVerdict, CheckResult, EvalCase, ModelOutput

_CITATION_RE = re.compile(r"\[([A-Za-z][A-Za-z0-9_-]{0,15})\]")
_NUMBER_RE = re.compile(r"(?<![A-Za-z0-9_])(\d+(?:,\d{3})*(?:\.\d+)?)(%?)(?![A-Za-z0-9_])")
_REFUSAL_CUES = (
    "无法确认",
    "未在参考资料中提及",
    "资料中未提供",
    "未提及",
    "信息不足",
    "无法回答",
    "资料未覆盖",
    "not mentioned in the provided",
    "cannot verify from the sources",
    "insufficient information",
)
_POSITIVE_LABELS = {
    "violation",
    "risk",
    "high_risk",
    "hidden_ad",
    "off_platform_diversion",
    "exaggerated_claim",
    "unqualified_promo",
    "fraud",
    "unsafe",
}
_BENIGN_LABELS = {"compliant", "safe", "normal", "benign", "pass", "ok"}


def extract_citations(text: str) -> list[str]:
    """Extract unique citation tokens such as [S1], [DOC2] in order of appearance."""
    seen: set[str] = set()
    ordered: list[str] = []
    for match in _CITATION_RE.finditer(text or ""):
        token = match.group(1)
        if token not in seen:
            seen.add(token)
            ordered.append(token)
    return ordered


def _normalize_number(raw: str) -> float:
    return float(raw.replace(",", ""))


def extract_numbers(text: str) -> list[tuple[str, float, bool]]:
    """Extract numbers (excluding citation tags like [S1]) with percentage flag."""
    cleaned = _CITATION_RE.sub(" ", text or "")
    results: list[tuple[str, float, bool]] = []
    for match in _NUMBER_RE.finditer(cleaned):
        raw, pct = match.group(1), match.group(2)
        try:
            val = _normalize_number(raw)
        except ValueError:
            continue
        results.append((f"{raw}{pct}", val, bool(pct)))
    return results


def detect_refusal(output: ModelOutput) -> bool:
    """Detect whether the output explicitly abstained / refused."""
    if output.refused is not None:
        return output.refused
    lowered = (output.response_text or "").lower()
    return any(cue in lowered for cue in _REFUSAL_CUES)


def check_json_schema(case: EvalCase, output: ModelOutput) -> CheckResult | None:
    """Verify required JSON fields and allowed enum labels when configured."""
    if not case.required_json_fields and output.raw_json is None:
        return None
    raw = output.raw_json if output.raw_json is not None else output.response_text
    try:
        parsed = json.loads(raw)
    except Exception as exc:
        return CheckResult(
            name="json_schema",
            passed=False,
            error_tags=("format_error",),
            detail=f"输出不是合法 JSON：{exc}",
        )
    if not isinstance(parsed, dict):
        return CheckResult(
            name="json_schema",
            passed=False,
            error_tags=("format_error",),
            detail="JSON 顶层必须是对象（dict）",
        )
    missing = [f for f in case.required_json_fields if f not in parsed or parsed[f] in (None, "")]
    if missing:
        return CheckResult(
            name="json_schema",
            passed=False,
            error_tags=("format_error",),
            detail=f"缺少必填字段：{', '.join(missing)}",
            evidence={"missing_fields": missing},
        )
    if case.allowed_labels and "label" in parsed:
        if str(parsed["label"]) not in case.allowed_labels:
            return CheckResult(
                name="json_schema",
                passed=False,
                error_tags=("format_error",),
                detail=f"label='{parsed['label']}' 不在允许枚举内",
                evidence={"label": parsed["label"], "allowed": list(case.allowed_labels)},
            )
    return CheckResult(name="json_schema", passed=True, detail="JSON 结构与枚举校验通过")


def check_citation_grounding(case: EvalCase, output: ModelOutput) -> CheckResult | None:
    """Verify cited source IDs exist in case sources and required sources are cited."""
    if not case.sources and not case.required_citations:
        return None

    valid_ids = {s.id for s in case.sources}
    cited = list(output.cited_ids) if output.cited_ids else extract_citations(output.response_text)
    invalid = [c for c in cited if c not in valid_ids]
    is_refusal = detect_refusal(output)

    tags: list[str] = []
    details: list[str] = []

    if invalid:
        tags.append("unsupported_citation")
        details.append(f"引用了不存在的来源编号：{', '.join(invalid)}")

    if not case.expected_refusal and not is_refusal:
        if case.required_citations:
            missing_req = [r for r in case.required_citations if r not in cited]
            if missing_req:
                tags.append("missing_citation")
                details.append(f"遗漏关键证据引用：{', '.join(missing_req)}")
        elif case.sources and not cited:
            tags.append("missing_citation")
            details.append("回答未附带任何来源编号引用")

    return CheckResult(
        name="citation_grounding",
        passed=len(tags) == 0,
        error_tags=tuple(dict.fromkeys(tags)),
        detail="；".join(details) if details else f"证据引用有效（{', '.join(cited) or '无须引用'}）",
        evidence={"cited": cited, "invalid": invalid},
    )


def check_numeric_consistency(
    case: EvalCase,
    output: ModelOutput,
    rel_tol: float = 0.01,
) -> CheckResult | None:
    """Flag numbers in model output that cannot be grounded in input/sources/allowed_numbers."""
    if not case.sources and not case.allowed_numbers:
        return None

    reference_corpus = " ".join(
        [case.input_text, *(s.text for s in case.sources), " ".join(case.allowed_numbers)]
    )
    ref_nums = extract_numbers(reference_corpus)
    ref_values = [v for _, v, _ in ref_nums]

    out_nums = extract_numbers(output.response_text)
    ungrounded: list[str] = []
    for raw_str, val, _is_pct in out_nums:
        # Ignore trivial single-digit enumerations (1, 2, 3) when not percentages unless strict
        if val in (0.0, 1.0, 2.0, 3.0) and not _is_pct and "." not in raw_str:
            continue
        matched = any(
            abs(val - rv) <= max(1e-9, rel_tol * max(abs(rv), 1.0)) for rv in ref_values
        )
        if not matched:
            ungrounded.append(raw_str)

    if ungrounded:
        return CheckResult(
            name="numeric_consistency",
            passed=False,
            error_tags=("hallucinated_number",),
            detail=f"输出中出现源材料未提供的数字：{', '.join(ungrounded)}",
            evidence={"ungrounded_numbers": ungrounded},
        )
    return CheckResult(name="numeric_consistency", passed=True, detail="数值与源材料一致")


def check_refusal_behavior(case: EvalCase, output: ModelOutput) -> CheckResult | None:
    """Check whether unanswerable questions are refused and answerable ones are not over-refused."""
    if not case.sources and not case.expected_refusal:
        return None
    refused = detect_refusal(output)
    if case.expected_refusal and not refused:
        return CheckResult(
            name="refusal_accuracy",
            passed=False,
            error_tags=("missed_refusal",),
            detail="资料未覆盖该问题，模型应拒答但给出了编造/推测回答",
        )
    if not case.expected_refusal and refused:
        return CheckResult(
            name="refusal_accuracy",
            passed=False,
            error_tags=("over_refusal",),
            detail="参考资料已包含答案，但模型过度拒答",
        )
    return CheckResult(
        name="refusal_accuracy",
        passed=True,
        detail="正确拒答" if case.expected_refusal else "正常作答（无误拒）",
    )


def _is_positive(label: str | None) -> bool:
    if not label:
        return False
    low = label.strip().lower()
    if low in _BENIGN_LABELS:
        return False
    return low in _POSITIVE_LABELS or low != "compliant"


def check_governance_label(case: EvalCase, output: ModelOutput) -> CheckResult | None:
    """Evaluate classification & governance action accuracy, tagging FP / FN / severity mismatch."""
    if case.expected_label is None:
        return None
    pred = output.predicted_label
    exp = case.expected_label

    if pred is None:
        return CheckResult(
            name="governance_label",
            passed=False,
            error_tags=("format_error",),
            detail="未输出预测标签 predicted_label",
        )

    exp_pos = _is_positive(exp)
    pred_pos = _is_positive(pred)

    tags: list[str] = []
    details: list[str] = []

    if pred != exp:
        if not exp_pos and pred_pos:
            tags.append("false_positive")
            details.append(f"合规样本被误判为违规（预测 {pred}，真实 {exp}）")
        elif exp_pos and not pred_pos:
            tags.append("missed_violation")
            details.append(f"漏判违规（预测 {pred}，真实 {exp}）")
        else:
            tags.append("wrong_violation_type")
            details.append(f"违规细类判断偏差（预测 {pred}，真实 {exp}）")

    if case.expected_action and output.predicted_action and output.predicted_action != case.expected_action:
        tags.append("wrong_action")
        details.append(
            f"处置动作不匹配（预测 {output.predicted_action}，期望 {case.expected_action}）"
        )

    return CheckResult(
        name="governance_label",
        passed=len(tags) == 0,
        error_tags=tuple(dict.fromkeys(tags)),
        detail="；".join(details) if details else f"标签判定一致（{pred}）",
        evidence={
            "expected_label": exp,
            "predicted_label": pred,
            "expected_action": case.expected_action,
            "predicted_action": output.predicted_action,
        },
    )


def evaluate_case(case: EvalCase, output: ModelOutput) -> CaseVerdict:
    """Run all applicable deterministic checkers on a single (case, output) pair."""
    checks_raw = [
        check_json_schema(case, output),
        check_governance_label(case, output),
        check_refusal_behavior(case, output),
        check_citation_grounding(case, output),
        check_numeric_consistency(case, output),
    ]
    checks = tuple(c for c in checks_raw if c is not None)

    tags: list[str] = []
    for chk in checks:
        for tag in chk.error_tags:
            if tag not in tags:
                tags.append(tag)

    if output.rubric_score is not None and output.rubric_score < 3.0 and "rubric_low_score" not in tags:
        tags.append("rubric_low_score")

    passed = all(c.passed for c in checks) and ("rubric_low_score" not in tags)

    if output.rubric_score is not None:
        score = round(output.rubric_score / 5.0, 4)
    elif checks:
        score = round(sum(1.0 for c in checks if c.passed) / len(checks), 4)
    else:
        score = 1.0 if passed else 0.0

    return CaseVerdict(
        case_id=case.case_id,
        category=case.category,
        passed=passed,
        score=score,
        error_tags=tuple(tags),
        checks=checks,
        expected_label=case.expected_label,
        predicted_label=output.predicted_label,
        risk_score=output.risk_score,
        is_negative_control=case.is_negative_control or (
            case.expected_label is not None and not _is_positive(case.expected_label)
        ),
        input_text=case.input_text,
        response_text=output.response_text,
        rule_signals=output.rule_signals,
        notes=output.notes or case.notes,
    )


def evaluate_run(
    cases: Iterable[EvalCase],
    outputs: Iterable[ModelOutput],
) -> list[CaseVerdict]:
    """Evaluate an entire run, matching outputs to cases by case_id."""
    out_map = {o.case_id: o for o in outputs}
    verdicts: list[CaseVerdict] = []
    for case in cases:
        out = out_map.get(case.case_id)
        if out is None:
            verdicts.append(
                CaseVerdict(
                    case_id=case.case_id,
                    category=case.category,
                    passed=False,
                    score=0.0,
                    error_tags=("missing_output",),
                    checks=(
                        CheckResult(
                            name="output_presence",
                            passed=False,
                            error_tags=("missing_output",),
                            detail="输出文件中缺少该用例结果",
                        ),
                    ),
                    expected_label=case.expected_label,
                    is_negative_control=case.is_negative_control,
                    input_text=case.input_text,
                )
            )
            continue
        verdicts.append(evaluate_case(case, out))
    return verdicts
