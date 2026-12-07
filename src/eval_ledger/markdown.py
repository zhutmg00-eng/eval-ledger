"""Clean Markdown renderers for run summaries, paired diffs, and judge calibration."""

from __future__ import annotations

from typing import Any


def _pct(val: float | None) -> str:
    if val is None:
        return "—"
    return f"{val * 100:.1f}%"


def _signed_pct(val: float) -> str:
    sign = "+" if val >= 0 else ""
    return f"{sign}{val * 100:.1f} pp"


def render_summary_markdown(summary: dict[str, Any]) -> str:
    lines = [
        f"# 评测汇总：{summary['version']}",
        "",
        f"- 样本总量：**{summary['total_cases']}** | 通过：**{summary['passed_cases']}** | 失败：**{summary['failed_cases']}**",
        f"- 总体通过率：**{_pct(summary['pass_rate'])}** | 平均得分：**{summary['avg_score']:.3f}**",
    ]
    bc = summary.get("binary_classification")
    if bc:
        lines.append(
            f"- 风险识别：Precision **{_pct(bc['precision'])}** / Recall **{_pct(bc['recall'])}** / "
            f"F1 **{_pct(bc['f1'])}** / FPR **{_pct(bc['fpr'])}**（TP={bc['tp']}, FP={bc['fp']}, FN={bc['fn']}, TN={bc['tn']}）"
        )
    if summary.get("taxonomy"):
        lines.extend(["", "## Badcase 归因分布（Pareto）", "", "| 错误标签 | 命中次数 | 样本占比 | 累计占比 |", "| :--- | :---: | :---: | :---: |"])
        for row in summary["taxonomy"]:
            lines.append(
                f"| `{row['tag']}` | {row['count']} | {_pct(row['case_rate'])} | {_pct(row['cumulative_share'])} |"
            )
    if summary.get("categories"):
        lines.extend(["", "## 分类别通过率", "", "| 场景类别 | 通过 / 总数 | 通过率 |", "| :--- | :---: | :---: |"])
        for cat in summary["categories"]:
            lines.append(f"| `{cat['category']}` | {cat['passed']} / {cat['total']} | {_pct(cat['pass_rate'])} |")
    return "\n".join(lines) + "\n"


def render_diff_markdown(diff: dict[str, Any]) -> str:
    b_sum = diff["base_summary"]
    c_sum = diff["candidate_summary"]
    d = diff["deltas"]
    cnt = diff["counts"]
    ci_lo, ci_hi = d["pass_rate_ci95"]

    lines = [
        f"# 版本回归对比：{diff['base_version']} → {diff['candidate_version']}",
        "",
        f"- 配对样本数：**{diff['paired_cases']}**",
        f"- 总体通过率：{_pct(b_sum['pass_rate'])} → **{_pct(c_sum['pass_rate'])}**（{_signed_pct(d['pass_rate'])}，Bootstrap 95% CI `[{ci_lo*100:+.1f} pp, {ci_hi*100:+.1f} pp]`）",
        f"- 配对变化：**修复 {cnt['fixed']}** | **回退 {cnt['regressed']}** | 持续通过 {cnt['still_pass']} | 持续失败 {cnt['still_fail']}",
        f"- Exact McNemar 检验：p = `{d['mcnemar_p_value']}`（{'达到 0.05 显著性' if d['statistically_significant_005'] else '未达 0.05 显著性'}）",
        "",
        "## 错误标签变化",
        "",
        f"| 错误标签 | {diff['base_version']} | {diff['candidate_version']} | 变化 |",
        "| :--- | :---: | :---: | :---: |",
    ]
    for row in diff["taxonomy_diff"]:
        sign = "+" if row["delta"] > 0 else ""
        lines.append(f"| `{row['tag']}` | {row['base_count']} | {row['cand_count']} | {sign}{row['delta']} |")

    if diff["regressed_ids"]:
        lines.extend(["", "## 新增回退用例（Regressions）", ""])
        for cid in diff["regressed_ids"]:
            lines.append(f"- `{cid}`")
    if diff["fixed_ids"]:
        lines.extend(["", "## 已修复用例（Fixed）", ""])
        for cid in diff["fixed_ids"]:
            lines.append(f"- `{cid}`")
    return "\n".join(lines) + "\n"


def render_agreement_markdown(report: dict[str, Any]) -> str:
    kw = "N/A (退化)" if report.get("quadratic_weighted_kappa") is None else f"{report['quadratic_weighted_kappa']:.3f}"
    ku = "N/A (退化)" if report.get("cohen_kappa") is None else f"{report['cohen_kappa']:.3f}"
    rho = "N/A" if report.get("spearman_rho") is None else f"{report['spearman_rho']:.3f}"
    lb = "N/A" if report.get("length_bias_rho") is None else f"{report['length_bias_rho']:+.3f}"

    lines = [
        f"# 人机一致性审计：{report['judge_version']}",
        "",
        f"- 评测样本数：**{report['total_items']}**",
        f"- 精确一致率：**{_pct(report['exact_match_rate'])}** | ±1 分一致率：**{_pct(report['within_1_rate'])}** | MAE：**{report['mae']:.3f}**",
        f"- Cohen's Kappa（无权）：`{ku}` | Quadratic Weighted Kappa：`{kw}` | Spearman ρ：`{rho}`",
        f"- 系统偏差（Judge - Human）：**{report['mean_bias']:+.3f}** | 长度偏好相关 ρ：`{lb}`",
    ]
    if report.get("warnings"):
        lines.extend(["", "## 校准告警", ""])
        for w in report["warnings"]:
            lines.append(f"- {w}")
    if report.get("disagreements"):
        lines.extend(["", "## 分歧最大的样本（Top 8）", "", "| 样本 | 类别 | Human | Judge | 差值 |", "| :--- | :--- | :---: | :---: | :---: |"])
        for item in report["disagreements"][:8]:
            lines.append(
                f"| `{item['item_id']}` | `{item['category']}` | {item['human_score']} | {item['judge_score']} | {item['diff']:+d} |"
            )
    return "\n".join(lines) + "\n"
