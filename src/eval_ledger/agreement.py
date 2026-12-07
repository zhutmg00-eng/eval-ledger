"""Human vs. LLM-as-a-Judge agreement, calibration, and bias diagnostics."""

from __future__ import annotations

import math
from collections import Counter
from typing import Any, Sequence

from .schema import JudgePair


def _ranks_with_ties(values: Sequence[float]) -> list[float]:
    """Compute average midranks for Spearman correlation."""
    n = len(values)
    order = sorted(range(n), key=lambda i: values[i])
    ranks = [0.0] * n
    i = 0
    while i < n:
        j = i
        while j + 1 < n and values[order[j + 1]] == values[order[i]]:
            j += 1
        avg_rank = (i + j) / 2.0 + 1.0
        for k in range(i, j + 1):
            ranks[order[k]] = avg_rank
        i = j + 1
    return ranks


def pearson_corr(xs: Sequence[float], ys: Sequence[float]) -> float | None:
    """Compute Pearson correlation; returns None if either series is constant."""
    n = len(xs)
    if n < 2 or n != len(ys):
        return None
    mx = sum(xs) / n
    my = sum(ys) / n
    num = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    dx = math.sqrt(sum((x - mx) ** 2 for x in xs))
    dy = math.sqrt(sum((y - my) ** 2 for y in ys))
    if dx == 0.0 or dy == 0.0:
        return None
    return round(num / (dx * dy), 4)


def spearman_corr(xs: Sequence[float], ys: Sequence[float]) -> float | None:
    """Compute Spearman rank correlation with tie handling."""
    if len(xs) < 2 or len(xs) != len(ys):
        return None
    return pearson_corr(_ranks_with_ties(xs), _ranks_with_ties(ys))


def cohen_kappa(
    human: Sequence[int],
    judge: Sequence[int],
    scale: Sequence[int] | None = None,
    quadratic_weights: bool = False,
) -> tuple[float | None, bool]:
    """Compute Cohen's Kappa (unweighted or quadratic-weighted) with degeneration guard.

    Returns (kappa, is_degenerate). When rating variance is zero (expected agreement pe == 1),
    kappa is mathematically undefined; we explicitly return (None, True) rather than a
    misleading 1.0.
    """
    n = len(human)
    if n == 0 or n != len(judge):
        return (None, True)

    labels = sorted(set(scale) if scale is not None else (set(human) | set(judge)))
    k = len(labels)
    if k < 2:
        return (None, True)

    idx = {lab: i for i, lab in enumerate(labels)}
    obs = [[0] * k for _ in range(k)]
    h_counts = [0] * k
    j_counts = [0] * k
    for h, j in zip(human, judge):
        if h not in idx or j not in idx:
            continue
        hi, ji = idx[h], idx[j]
        obs[hi][ji] += 1
        h_counts[hi] += 1
        j_counts[ji] += 1

    if quadratic_weights:
        denom = float((k - 1) ** 2)
        obs_dis = 0.0
        exp_dis = 0.0
        for i in range(k):
            for j in range(k):
                w = ((i - j) ** 2) / denom
                obs_dis += w * (obs[i][j] / n)
                exp_dis += w * ((h_counts[i] / n) * (j_counts[j] / n))
        if exp_dis == 0.0:
            return (None, True)
        return (round(1.0 - (obs_dis / exp_dis), 4), False)

    po = sum(obs[i][i] for i in range(k)) / n
    pe = sum((h_counts[i] / n) * (j_counts[i] / n) for i in range(k))
    if abs(1.0 - pe) < 1e-12:
        return (None, True)
    return (round((po - pe) / (1.0 - pe), 4), False)


def evaluate_agreement(
    pairs: Sequence[JudgePair],
    scale: tuple[int, ...] = (1, 2, 3, 4, 5),
    version_label: str | None = None,
) -> dict[str, Any]:
    """Audit agreement, calibration bias, length bias, and disagreement slice."""
    n = len(pairs)
    label = version_label or (pairs[0].judge_version if pairs else "judge")
    if n == 0:
        return {
            "judge_version": label,
            "total_items": 0,
            "warnings": ["样本为空，无法计算一致性指标"],
        }

    human = [p.human_score for p in pairs]
    judge = [p.judge_score for p in pairs]
    diffs = [j - h for h, j in zip(human, judge)]
    abs_diffs = [abs(d) for d in diffs]

    exact_rate = round(sum(1 for d in abs_diffs if d == 0) / n, 4)
    within_1_rate = round(sum(1 for d in abs_diffs if d <= 1) / n, 4)
    mae = round(sum(abs_diffs) / n, 4)
    mean_bias = round(sum(diffs) / n, 4)
    over_rate = round(sum(1 for d in diffs if d > 0) / n, 4)
    under_rate = round(sum(1 for d in diffs if d < 0) / n, 4)

    kappa_unw, unw_deg = cohen_kappa(human, judge, scale=scale, quadratic_weights=False)
    kappa_qw, qw_deg = cohen_kappa(human, judge, scale=scale, quadratic_weights=True)
    rho = spearman_corr(human, judge)

    # Length bias check: correlation between response_length and (judge - human)
    with_len = [p for p in pairs if p.response_length > 0]
    length_bias_rho = (
        spearman_corr(
            [p.response_length for p in with_len],
            [p.judge_score - p.human_score for p in with_len],
        )
        if len(with_len) >= 5
        else None
    )

    warnings: list[str] = []
    if unw_deg or qw_deg:
        warnings.append("评分存在零变异退化（某一方全为同一分值），Cohen's Kappa 不可作为信度证据。")
    if abs(mean_bias) >= 0.35:
        direction = "偏宽松（打分偏高）" if mean_bias > 0 else "偏严格（打分偏低）"
        warnings.append(f"Judge 存在系统性偏差：平均偏差 {mean_bias:+.2f} 分，整体{direction}。")
    if length_bias_rho is not None and length_bias_rho >= 0.35:
        warnings.append(
            f"检测到明显长度偏好（verbosity bias）：回复字数与 (Judge - Human) 秩相关 ρ = {length_bias_rho:+.2f}。"
        )

    # Confusion matrix
    matrix: list[list[int]] = []
    for h_val in scale:
        row = [sum(1 for h, j in zip(human, judge) if h == h_val and j == j_val) for j_val in scale]
        matrix.append(row)

    # Disagreement slice (sorted by severity)
    disagreements = [
        {
            "item_id": p.item_id,
            "category": p.category,
            "human_score": p.human_score,
            "judge_score": p.judge_score,
            "diff": p.judge_score - p.human_score,
            "response_length": p.response_length,
            "prompt_summary": p.prompt_summary,
            "human_rationale": p.human_rationale,
            "judge_rationale": p.judge_rationale,
        }
        for p in pairs
        if p.human_score != p.judge_score
    ]
    disagreements.sort(key=lambda x: (-abs(x["diff"]), x["item_id"]))

    # Per-category summary
    by_cat: Counter[str] = Counter(p.category for p in pairs)
    categories = []
    for cat in sorted(by_cat):
        sub = [p for p in pairs if p.category == cat]
        sub_diffs = [p.judge_score - p.human_score for p in sub]
        categories.append(
            {
                "category": cat,
                "count": len(sub),
                "exact_match": round(sum(1 for d in sub_diffs if d == 0) / len(sub), 4),
                "mae": round(sum(abs(d) for d in sub_diffs) / len(sub), 4),
                "mean_bias": round(sum(sub_diffs) / len(sub), 4),
            }
        )

    return {
        "judge_version": label,
        "total_items": n,
        "scale": list(scale),
        "exact_match_rate": exact_rate,
        "within_1_rate": within_1_rate,
        "mae": mae,
        "mean_bias": mean_bias,
        "over_score_rate": over_rate,
        "under_score_rate": under_rate,
        "cohen_kappa": kappa_unw,
        "quadratic_weighted_kappa": kappa_qw,
        "kappa_degenerate": unw_deg or qw_deg,
        "spearman_rho": rho,
        "length_bias_rho": length_bias_rho,
        "confusion_matrix": matrix,
        "categories": categories,
        "disagreement_count": len(disagreements),
        "disagreements": disagreements,
        "warnings": warnings,
    }
