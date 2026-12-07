"""Evaluation metrics, taxonomy aggregation, and governance threshold simulation."""

from __future__ import annotations

from collections import Counter, defaultdict
from typing import Any, Sequence

from .checkers import _is_positive
from .schema import CaseVerdict, ModelOutput


def _safe_div(num: float, den: float) -> float:
    return round(num / den, 4) if den else 0.0


def summarize_verdicts(
    verdicts: Sequence[CaseVerdict],
    outputs: Sequence[ModelOutput] | None = None,
    version: str = "run",
) -> dict[str, Any]:
    """Compute overall KPI summary, binary risk metrics, per-category breakdown, and error taxonomy."""
    total = len(verdicts)
    passed = sum(1 for v in verdicts if v.passed)
    pass_rate = _safe_div(passed, total)
    avg_score = _safe_div(sum(v.score for v in verdicts), total)

    # Check-specific pass rates
    check_totals: Counter[str] = Counter()
    check_passes: Counter[str] = Counter()
    for v in verdicts:
        for chk in v.checks:
            check_totals[chk.name] += 1
            if chk.passed:
                check_passes[chk.name] += 1
    check_rates = {
        name: _safe_div(check_passes[name], count) for name, count in sorted(check_totals.items())
    }

    # Binary governance classification metrics (when expected_label is present)
    labeled = [v for v in verdicts if v.expected_label is not None]
    binary_metrics: dict[str, Any] | None = None
    if labeled:
        tp = fp = fn = tn = exact = 0
        for v in labeled:
            exp_pos = _is_positive(v.expected_label)
            pred_pos = _is_positive(v.predicted_label)
            if v.predicted_label == v.expected_label:
                exact += 1
            if exp_pos and pred_pos:
                tp += 1
            elif not exp_pos and pred_pos:
                fp += 1
            elif exp_pos and not pred_pos:
                fn += 1
            else:
                tn += 1
        precision = _safe_div(tp, tp + fp)
        recall = _safe_div(tp, tp + fn)
        f1 = _safe_div(2 * precision * recall, precision + recall)
        fpr = _safe_div(fp, fp + tn)
        fnr = _safe_div(fn, fn + tp)
        binary_metrics = {
            "total_labeled": len(labeled),
            "exact_label_accuracy": _safe_div(exact, len(labeled)),
            "tp": tp,
            "fp": fp,
            "fn": fn,
            "tn": tn,
            "precision": precision,
            "recall": recall,
            "f1": f1,
            "fpr": fpr,
            "fnr": fnr,
        }

    # Negative control false positive rate
    neg_controls = [v for v in verdicts if v.is_negative_control]
    neg_fp = sum(1 for v in neg_controls if not v.passed)
    negative_control_metrics = (
        {
            "total": len(neg_controls),
            "false_positives": neg_fp,
            "false_positive_rate": _safe_div(neg_fp, len(neg_controls)),
        }
        if neg_controls
        else None
    )

    # Badcase taxonomy Pareto distribution
    tag_counter: Counter[str] = Counter()
    for v in verdicts:
        for t in v.error_tags:
            tag_counter[t] += 1
    total_tag_hits = sum(tag_counter.values())
    cumulative = 0.0
    taxonomy: list[dict[str, Any]] = []
    for tag, count in tag_counter.most_common():
        share = _safe_div(count, total_tag_hits)
        cumulative = round(min(1.0, cumulative + share), 4)
        taxonomy.append(
            {
                "tag": tag,
                "count": count,
                "case_rate": _safe_div(count, total),
                "share": share,
                "cumulative_share": cumulative,
            }
        )

    # Category breakdown
    by_cat: dict[str, list[CaseVerdict]] = defaultdict(list)
    for v in verdicts:
        by_cat[v.category].append(v)
    categories = [
        {
            "category": cat,
            "total": len(items),
            "passed": sum(1 for x in items if x.passed),
            "pass_rate": _safe_div(sum(1 for x in items if x.passed), len(items)),
            "failed_ids": [x.case_id for x in items if not x.passed],
        }
        for cat, items in sorted(by_cat.items())
    ]

    # Latency & token usage (optional)
    ops: dict[str, Any] = {}
    if outputs:
        latencies = [o.latency_ms for o in outputs if o.latency_ms is not None]
        tokens = [o.tokens for o in outputs if o.tokens is not None]
        if latencies:
            s_lat = sorted(latencies)
            p95_idx = min(len(s_lat) - 1, int(0.95 * (len(s_lat) - 1)))
            ops["avg_latency_ms"] = round(sum(latencies) / len(latencies), 1)
            ops["p95_latency_ms"] = round(s_lat[p95_idx], 1)
        if tokens:
            ops["avg_tokens"] = round(sum(tokens) / len(tokens), 1)
            ops["total_tokens"] = sum(tokens)

    return {
        "version": version,
        "total_cases": total,
        "passed_cases": passed,
        "failed_cases": total - passed,
        "pass_rate": pass_rate,
        "avg_score": avg_score,
        "check_rates": check_rates,
        "binary_classification": binary_metrics,
        "negative_controls": negative_control_metrics,
        "taxonomy": taxonomy,
        "categories": categories,
        "ops": ops,
    }


def sweep_thresholds(
    verdicts: Sequence[CaseVerdict],
    thresholds: Sequence[float] | None = None,
) -> list[dict[str, Any]]:
    """Simulate governance precision/recall/FPR tradeoff across risk_score thresholds."""
    scored = [
        v for v in verdicts if v.expected_label is not None and v.risk_score is not None
    ]
    if not scored:
        return []
    grid = (
        list(thresholds)
        if thresholds is not None
        else [round(0.10 + 0.05 * i, 2) for i in range(17)]
    )
    curve: list[dict[str, Any]] = []
    for th in grid:
        tp = fp = fn = tn = 0
        for v in scored:
            exp_pos = _is_positive(v.expected_label)
            pred_pos = (v.risk_score or 0.0) >= th
            if exp_pos and pred_pos:
                tp += 1
            elif not exp_pos and pred_pos:
                fp += 1
            elif exp_pos and not pred_pos:
                fn += 1
            else:
                tn += 1
        prec = _safe_div(tp, tp + fp)
        rec = _safe_div(tp, tp + fn)
        f1 = _safe_div(2 * prec * rec, prec + rec)
        fpr = _safe_div(fp, fp + tn)
        curve.append(
            {
                "threshold": th,
                "tp": tp,
                "fp": fp,
                "fn": fn,
                "tn": tn,
                "precision": prec,
                "recall": rec,
                "f1": f1,
                "fpr": fpr,
            }
        )
    return curve
