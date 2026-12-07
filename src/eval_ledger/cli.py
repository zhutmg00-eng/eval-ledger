"""Command-line interface for eval-ledger."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Sequence

from .agreement import evaluate_agreement
from .checkers import evaluate_run
from .diff import compare_runs
from .io import load_cases, load_judge_pairs, load_outputs, save_json
from .markdown import (
    render_agreement_markdown,
    render_diff_markdown,
    render_summary_markdown,
)
from .metrics import summarize_verdicts, sweep_thresholds
from .report import build_site, render_html_workbench
from .runner import run_cases_to_jsonl


def _emit(text: str, out: str | None) -> None:
    if out:
        p = Path(out)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")
    else:
        sys.stdout.write(text)


def cmd_score(args: argparse.Namespace) -> int:
    cases = load_cases(args.cases)
    outputs = load_outputs(args.outputs, default_version=args.version)
    verdicts = evaluate_run(cases, outputs)
    ver = args.version or (outputs[0].version if outputs else Path(args.outputs).stem)
    summary = summarize_verdicts(verdicts, outputs, version=ver)
    curve = sweep_thresholds(verdicts)
    payload = {
        "summary": summary,
        "threshold_curve": curve,
        "verdicts": [v.to_dict() for v in verdicts],
    }
    if args.format == "json":
        _emit(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", args.out)
    else:
        _emit(render_summary_markdown(summary), args.out)
    return 0


def cmd_diff(args: argparse.Namespace) -> int:
    cases = load_cases(args.cases)
    base_out = load_outputs(args.base, default_version=args.base_name)
    cand_out = load_outputs(args.cand, default_version=args.cand_name)
    b_ver = args.base_name or (base_out[0].version if base_out else Path(args.base).stem)
    c_ver = args.cand_name or (cand_out[0].version if cand_out else Path(args.cand).stem)
    b_verdicts = evaluate_run(cases, base_out)
    c_verdicts = evaluate_run(cases, cand_out)
    diff = compare_runs(b_verdicts, c_verdicts, base_version=b_ver, cand_version=c_ver)

    if args.format == "json":
        _emit(json.dumps(diff, ensure_ascii=False, indent=2) + "\n", args.out)
    elif args.format == "html":
        curves = {}
        bc = sweep_thresholds(b_verdicts)
        cc = sweep_thresholds(c_verdicts)
        if bc:
            curves[b_ver] = bc
        if cc:
            curves[c_ver] = cc
        suite = {
            "id": "cli_diff",
            "title": f"回归对比：{b_ver} → {c_ver}",
            "subtitle": f"共 {diff['paired_cases']} 例配对样本",
            "synthetic_notice": "",
            "type": "eval",
            "runs": [diff["base_summary"], diff["candidate_summary"]],
            "diffs": {f"{b_ver}__to__{c_ver}": diff},
            "threshold_curves": curves,
        }
        _emit(render_html_workbench([suite]), args.out)
    else:
        _emit(render_diff_markdown(diff), args.out)
    return 0


def cmd_audit_judge(args: argparse.Namespace) -> int:
    pairs = load_judge_pairs(args.annotations)
    rep = evaluate_agreement(pairs, version_label=args.version)
    if args.format == "json":
        _emit(json.dumps(rep, ensure_ascii=False, indent=2) + "\n", args.out)
    elif args.format == "html":
        suite = {
            "id": "cli_judge",
            "title": f"人机一致性审计：{rep['judge_version']}",
            "subtitle": f"共 {rep['total_items']} 组人工 vs. 裁判评分",
            "synthetic_notice": "",
            "type": "judge",
            "judges": [rep],
        }
        _emit(render_html_workbench([suite]), args.out)
    else:
        _emit(render_agreement_markdown(rep), args.out)
    return 0


def cmd_run(args: argparse.Namespace) -> int:
    cases = load_cases(args.cases)
    prompt = Path(args.prompt).read_text(encoding="utf-8") if Path(args.prompt).is_file() else args.prompt
    out_file = run_cases_to_jsonl(
        cases=cases,
        system_prompt=prompt,
        out_path=args.out,
        version=args.version,
        model=args.model,
        base_url=args.base_url,
        dry_run=args.dry_run,
    )
    print(f"Wrote {len(cases)} outputs to {out_file}")
    return 0


def cmd_build_site(args: argparse.Namespace) -> int:
    index_path, bundles = build_site(args.examples_dir, args.out_dir)
    print(f"Built {index_path} with {len(bundles)} suites.")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="eval-ledger",
        description="Lightweight LLM evaluation, badcase attribution, paired diff, and judge calibration.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_score = sub.add_parser("score", help="Score one model output JSONL against benchmark cases.")
    p_score.add_argument("--cases", required=True)
    p_score.add_argument("--outputs", required=True)
    p_score.add_argument("--version", default=None)
    p_score.add_argument("--format", choices=["md", "json"], default="md")
    p_score.add_argument("--out", default=None)
    p_score.set_defaults(func=cmd_score)

    p_diff = sub.add_parser("diff", help="Compare base vs. candidate outputs over paired cases.")
    p_diff.add_argument("--cases", required=True)
    p_diff.add_argument("--base", required=True)
    p_diff.add_argument("--cand", required=True)
    p_diff.add_argument("--base-name", default=None)
    p_diff.add_argument("--cand-name", default=None)
    p_diff.add_argument("--format", choices=["md", "json", "html"], default="md")
    p_diff.add_argument("--out", default=None)
    p_diff.set_defaults(func=cmd_diff)

    p_judge = sub.add_parser("audit-judge", help="Audit Human vs. LLM-as-a-Judge agreement & bias.")
    p_judge.add_argument("--annotations", required=True)
    p_judge.add_argument("--version", default=None)
    p_judge.add_argument("--format", choices=["md", "json", "html"], default="md")
    p_judge.add_argument("--out", default=None)
    p_judge.set_defaults(func=cmd_audit_judge)

    p_run = sub.add_parser("run", help="Run cases against an OpenAI-compatible API or --dry-run.")
    p_run.add_argument("--cases", required=True)
    p_run.add_argument("--prompt", required=True, help="System prompt text or path to prompt file.")
    p_run.add_argument("--out", required=True)
    p_run.add_argument("--version", default="run")
    p_run.add_argument("--model", default="deepseek-chat")
    p_run.add_argument("--base-url", default=None)
    p_run.add_argument("--dry-run", action="store_true")
    p_run.set_defaults(func=cmd_run)

    p_site = sub.add_parser("build-site", help="Build interactive HTML workbench for all example suites.")
    p_site.add_argument("--examples-dir", default="examples")
    p_site.add_argument("--out-dir", default="docs")
    p_site.set_defaults(func=cmd_build_site)

    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
