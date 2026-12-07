"""Paired version comparison, exact McNemar test, bootstrap CI, and taxonomy diff."""

from __future__ import annotations

import math
import random
from collections import Counter
from typing import Any, Sequence

from .metrics import summarize_verdicts
from .schema import CaseVerdict


def exact_mcnemar_pvalue(fixed: int, regressed: int) -> float:
    """Two-sided exact McNemar p-value using binomial distribution B(n, 0.5)."""
    n = fixed + regressed
    if n == 0:
        return 1.0
    k = min(fixed, regressed)
    # Two-sided exact tail probability: 2 * sum_{i=0..k} C(n, i) * 0.5^n
    tail = sum(math.comb(n, i) for i in range(k + 1)) * (0.5**n)
    return round(min(1.0, 2.0 * tail), 6)


def bootstrap_delta_ci(
    deltas: Sequence[float],
    n_resamples: int = 2000,
    seed: int = 42,
    alpha: float = 0.05,
) -> tuple[float, float]:
    """Deterministic percentile bootstrap confidence interval for mean paired delta."""
    n = len(deltas)
    if n == 0:
        return (0.0, 0.0)
    if all(d == deltas[0] for d in deltas):
        val = round(deltas[0], 4)
        return (val, val)
    rng = random.Random(seed)
    means: list[float] = []
    for _ in range(n_resamples):
        total = 0.0
        for _j in range(n):
            total += deltas[rng.randrange(n)]
        means.append(total / n)
    means.sort()
    lo_idx = max(0, int((alpha / 2.0) * n_resamples))
    hi_idx = min(n_resamples - 1, int((1.0 - alpha / 2.0) * n_resamples))
    return (round(means[lo_idx], 4), round(means[hi_idx], 4))


def compare_runs(
    base_verdicts: Sequence[CaseVerdict],
    cand_verdicts: Sequence[CaseVerdict],
    base_version: str = "base",
    cand_version: str = "candidate",
    n_resamples: int = 2000,
    seed: int = 42,
) -> dict[str, Any]:
    """Compare two evaluated runs over paired case IDs."""
    base_map = {v.case_id: v for v in base_verdicts}
    cand_map = {v.case_id: v for v in cand_verdicts}
    shared_ids = [v.case_id for v in base_verdicts if v.case_id in cand_map]

    base_summary = summarize_verdicts([base_map[cid] for cid in shared_ids], version=base_version)
    cand_summary = summarize_verdicts([cand_map[cid] for cid in shared_ids], version=cand_version)

    fixed_cases: list[dict[str, Any]] = []
    regressed_cases: list[dict[str, Any]] = []
    still_fail_cases: list[dict[str, Any]] = []
    still_pass_count = 0

    pass_deltas: list[float] = []
    score_deltas: list[float] = []
    case_diffs: list[dict[str, Any]] = []

    for cid in shared_ids:
        b = base_map[cid]
        c = cand_map[cid]
        b_pass = 1.0 if b.passed else 0.0
        c_pass = 1.0 if c.passed else 0.0
        pass_deltas.append(c_pass - b_pass)
        score_deltas.append(c.score - b.score)

        if not b.passed and c.passed:
            status = "fixed"
        elif b.passed and not c.passed:
            status = "regressed"
        elif b.passed and c.passed:
            status = "still_pass"
            still_pass_count += 1
        else:
            status = "still_fail"

        item = {
            "case_id": cid,
            "category": c.category,
            "status": status,
            "input_text": c.input_text,
            "expected_label": c.expected_label,
            "is_negative_control": c.is_negative_control,
            "base": {
                "passed": b.passed,
                "score": b.score,
                "predicted_label": b.predicted_label,
                "risk_score": b.risk_score,
                "error_tags": list(b.error_tags),
                "response_text": b.response_text,
                "rule_signals": list(b.rule_signals),
                "check_details": [
                    {"name": chk.name, "passed": chk.passed, "detail": chk.detail}
                    for chk in b.checks
                ],
                "notes": b.notes,
            },
            "candidate": {
                "passed": c.passed,
                "score": c.score,
                "predicted_label": c.predicted_label,
                "risk_score": c.risk_score,
                "error_tags": list(c.error_tags),
                "response_text": c.response_text,
                "rule_signals": list(c.rule_signals),
                "check_details": [
                    {"name": chk.name, "passed": chk.passed, "detail": chk.detail}
                    for chk in c.checks
                ],
                "notes": c.notes,
            },
        }
        case_diffs.append(item)
        if status == "fixed":
            fixed_cases.append(item)
        elif status == "regressed":
            regressed_cases.append(item)
        elif status == "still_fail":
            still_fail_cases.append(item)

    pass_rate_delta = round(cand_summary["pass_rate"] - base_summary["pass_rate"], 4)
    score_delta = round(cand_summary["avg_score"] - base_summary["avg_score"], 4)
    pass_ci = bootstrap_delta_ci(pass_deltas, n_resamples=n_resamples, seed=seed)
    score_ci = bootstrap_delta_ci(score_deltas, n_resamples=n_resamples, seed=seed)
    p_value = exact_mcnemar_pvalue(len(fixed_cases), len(regressed_cases))

    # Error tag delta
    base_tags: Counter[str] = Counter()
    cand_tags: Counter[str] = Counter()
    for cid in shared_ids:
        base_tags.update(base_map[cid].error_tags)
        cand_tags.update(cand_map[cid].error_tags)
    all_tags = sorted(set(base_tags) | set(cand_tags))
    taxonomy_diff = [
        {
            "tag": tag,
            "base_count": base_tags[tag],
            "cand_count": cand_tags[tag],
            "delta": cand_tags[tag] - base_tags[tag],
        }
        for tag in all_tags
    ]
    taxonomy_diff.sort(key=lambda row: (-row["base_count"], -row["cand_count"], row["tag"]))

    return {
        "base_version": base_version,
        "candidate_version": cand_version,
        "paired_cases": len(shared_ids),
        "base_summary": base_summary,
        "candidate_summary": cand_summary,
        "counts": {
            "fixed": len(fixed_cases),
            "regressed": len(regressed_cases),
            "still_pass": still_pass_count,
            "still_fail": len(still_fail_cases),
        },
        "deltas": {
            "pass_rate": pass_rate_delta,
            "pass_rate_ci95": list(pass_ci),
            "avg_score": score_delta,
            "avg_score_ci95": list(score_ci),
            "mcnemar_p_value": p_value,
            "statistically_significant_005": p_value < 0.05,
        },
        "taxonomy_diff": taxonomy_diff,
        "fixed_ids": [x["case_id"] for x in fixed_cases],
        "regressed_ids": [x["case_id"] for x in regressed_cases],
        "cases": case_diffs,
    }
