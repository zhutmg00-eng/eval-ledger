"""Single-file interactive HTML report & multi-suite GitHub Pages workbench generator."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .agreement import evaluate_agreement
from .checkers import evaluate_run
from .diff import compare_runs
from .io import load_cases, load_judge_pairs, load_outputs
from .metrics import summarize_verdicts, sweep_thresholds


def build_suite_bundle(suite_dir: str | Path) -> dict[str, Any]:
    """Evaluate all runs or judge files in a suite directory and return a JSON-serializable bundle."""
    sdir = Path(suite_dir)
    manifest = json.loads((sdir / "suite.json").read_text(encoding="utf-8"))
    stype = manifest.get("type", "eval")

    if stype == "judge":
        judges_out: list[dict[str, Any]] = []
        for entry in manifest["judges"]:
            pairs = load_judge_pairs(sdir / entry["path"])
            rep = evaluate_agreement(pairs, version_label=entry["version"])
            rep["label"] = entry.get("label", entry["version"])
            judges_out.append(rep)
        return {
            "id": manifest["id"],
            "title": manifest["title"],
            "subtitle": manifest.get("subtitle", ""),
            "synthetic_notice": manifest.get("synthetic_notice", ""),
            "type": "judge",
            "judges": judges_out,
        }

    cases = load_cases(sdir / manifest["cases"])
    runs_summary: list[dict[str, Any]] = []
    verdicts_by_ver: dict[str, list[Any]] = {}
    curves_by_ver: dict[str, list[dict[str, Any]]] = {}

    for entry in manifest["runs"]:
        ver = entry["version"]
        outputs = load_outputs(sdir / entry["path"], default_version=ver)
        verdicts = evaluate_run(cases, outputs)
        verdicts_by_ver[ver] = verdicts
        summary = summarize_verdicts(verdicts, outputs, version=ver)
        summary["label"] = entry.get("label", ver)
        runs_summary.append(summary)
        curve = sweep_thresholds(verdicts)
        if curve:
            curves_by_ver[ver] = curve

    # Precompute all forward pairs (v_i -> v_j for i < j)
    diffs: dict[str, dict[str, Any]] = {}
    run_versions = [entry["version"] for entry in manifest["runs"]]
    for i in range(len(run_versions)):
        for j in range(i + 1, len(run_versions)):
            b_ver, c_ver = run_versions[i], run_versions[j]
            key = f"{b_ver}__to__{c_ver}"
            diffs[key] = compare_runs(
                verdicts_by_ver[b_ver],
                verdicts_by_ver[c_ver],
                base_version=b_ver,
                cand_version=c_ver,
            )

    return {
        "id": manifest["id"],
        "title": manifest["title"],
        "subtitle": manifest.get("subtitle", ""),
        "synthetic_notice": manifest.get("synthetic_notice", ""),
        "type": "eval",
        "runs": runs_summary,
        "diffs": diffs,
        "threshold_curves": curves_by_ver,
    }


def render_html_workbench(
    suites: list[dict[str, Any]],
    page_title: str = "eval-ledger · LLM 评测与 Badcase 迭代账本",
    repo_url: str = "https://github.com/zhutmg00-eng/eval-ledger",
) -> str:
    """Render a self-contained single-file interactive HTML report (zero external CDN)."""
    data_json = json.dumps({"suites": suites, "repo_url": repo_url}, ensure_ascii=False)
    # Prevent accidental closing script tags inside JSON
    safe_json = data_json.replace("</", "<\\/")

    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{page_title}</title>
  <style>
    :root {{
      --bg: #f7f8fa;
      --surface: #ffffff;
      --surface-alt: #f1f5f9;
      --border: #e2e8f0;
      --border-strong: #cbd5e1;
      --ink: #0f172a;
      --muted: #475569;
      --subtle: #64748b;
      --accent: #0f766e;
      --accent-soft: #f0fdfa;
      --accent-border: #99f6e4;
      --green: #15803d;
      --green-bg: #f0fdf4;
      --red: #b91c1c;
      --red-bg: #fef2f2;
      --amber: #b45309;
      --amber-bg: #fffbeb;
      --radius: 8px;
    }}
    * {{ box-sizing: border-box; }}
    html, body {{
      margin: 0;
      padding: 0;
      background: var(--bg);
      color: var(--ink);
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", "PingFang SC", "Microsoft YaHei", sans-serif;
      font-size: 14px;
      line-height: 1.55;
      -webkit-font-smoothing: antialiased;
    }}
    a {{ color: var(--accent); text-decoration: none; }}
    a:hover {{ text-decoration: underline; }}
    code {{
      font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
      font-size: 12px;
      background: var(--surface-alt);
      padding: 1px 5px;
      border-radius: 4px;
    }}
    .wrap {{
      max-width: 1120px;
      margin: 0 auto;
      padding: 24px 20px 64px;
    }}
    header.topbar {{
      display: flex;
      justify-content: space-between;
      align-items: flex-start;
      flex-wrap: wrap;
      gap: 12px;
      padding-bottom: 18px;
      border-bottom: 1px solid var(--border);
      margin-bottom: 20px;
    }}
    .brand h1 {{
      margin: 0;
      font-size: 20px;
      font-weight: 700;
      letter-spacing: -0.01em;
    }}
    .brand p {{
      margin: 4px 0 0;
      color: var(--muted);
      font-size: 13px;
    }}
    .top-links {{
      display: flex;
      gap: 10px;
      align-items: center;
      font-size: 13px;
    }}
    .top-links a {{
      padding: 6px 12px;
      border: 1px solid var(--border);
      border-radius: 6px;
      background: var(--surface);
      color: var(--ink);
      font-weight: 500;
    }}
    .top-links a:hover {{
      border-color: var(--accent);
      color: var(--accent);
      text-decoration: none;
    }}
    .tabs {{
      display: flex;
      flex-wrap: wrap;
      gap: 8px;
      margin-bottom: 18px;
    }}
    .tab-btn {{
      border: 1px solid var(--border);
      background: var(--surface);
      color: var(--muted);
      padding: 8px 14px;
      border-radius: 6px;
      cursor: pointer;
      font-size: 13px;
      font-weight: 500;
      transition: border-color 0.15s, color 0.15s, background 0.15s;
    }}
    .tab-btn:hover {{
      border-color: var(--border-strong);
      color: var(--ink);
    }}
    .tab-btn.active {{
      background: var(--accent);
      border-color: var(--accent);
      color: #ffffff;
    }}
    .notice {{
      background: var(--surface);
      border: 1px solid var(--border);
      border-left: 3px solid var(--accent);
      border-radius: var(--radius);
      padding: 10px 14px;
      font-size: 13px;
      color: var(--muted);
      margin-bottom: 18px;
    }}
    .notice strong {{ color: var(--ink); }}
    .grid-4 {{
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
      gap: 12px;
      margin-bottom: 18px;
    }}
    .grid-2 {{
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(340px, 1fr));
      gap: 16px;
      margin-bottom: 18px;
    }}
    .card {{
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: var(--radius);
      padding: 16px 18px;
      margin-bottom: 16px;
    }}
    .card h2 {{
      margin: 0 0 12px;
      font-size: 15px;
      font-weight: 600;
      display: flex;
      justify-content: space-between;
      align-items: center;
      flex-wrap: wrap;
      gap: 8px;
    }}
    .kpi {{
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: var(--radius);
      padding: 14px 16px;
    }}
    .kpi-label {{
      font-size: 12px;
      color: var(--subtle);
      margin-bottom: 4px;
    }}
    .kpi-val {{
      font-size: 24px;
      font-weight: 700;
      font-variant-numeric: tabular-nums;
      letter-spacing: -0.02em;
    }}
    .kpi-sub {{
      font-size: 12px;
      color: var(--muted);
      margin-top: 4px;
      font-variant-numeric: tabular-nums;
    }}
    .pos {{ color: var(--green); }}
    .neg {{ color: var(--red); }}
    .warn {{ color: var(--amber); }}
    table {{
      width: 100%;
      border-collapse: collapse;
      font-size: 13px;
      font-variant-numeric: tabular-nums;
    }}
    th, td {{
      padding: 8px 10px;
      border-bottom: 1px solid var(--border);
      text-align: left;
      vertical-align: top;
    }}
    th {{
      font-weight: 600;
      color: var(--muted);
      background: var(--surface-alt);
      font-size: 12px;
    }}
    .num {{ text-align: right; white-space: nowrap; }}
    .badge {{
      display: inline-block;
      padding: 2px 7px;
      border-radius: 999px;
      font-size: 11px;
      font-weight: 600;
      white-space: nowrap;
    }}
    .badge-fixed {{ background: var(--green-bg); color: var(--green); border: 1px solid #bbf7d0; }}
    .badge-regressed {{ background: var(--red-bg); color: var(--red); border: 1px solid #fecaca; }}
    .badge-fail {{ background: var(--amber-bg); color: var(--amber); border: 1px solid #fde68a; }}
    .badge-pass {{ background: var(--surface-alt); color: var(--muted); border: 1px solid var(--border); }}
    .tag {{
      display: inline-block;
      font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
      font-size: 11px;
      padding: 1px 6px;
      border-radius: 4px;
      background: var(--surface-alt);
      color: var(--ink);
      margin: 1px 4px 1px 0;
      border: 1px solid var(--border);
    }}
    .tag-err {{
      background: var(--red-bg);
      color: var(--red);
      border-color: #fecaca;
    }}
    .controls {{
      display: flex;
      flex-wrap: wrap;
      gap: 8px;
      align-items: center;
      margin-bottom: 12px;
    }}
    select, input[type="text"], textarea {{
      border: 1px solid var(--border-strong);
      border-radius: 6px;
      padding: 6px 10px;
      font-size: 13px;
      background: var(--surface);
      color: var(--ink);
      font-family: inherit;
    }}
    .pill-btn {{
      border: 1px solid var(--border);
      background: var(--surface);
      color: var(--muted);
      padding: 5px 10px;
      border-radius: 999px;
      font-size: 12px;
      cursor: pointer;
    }}
    .pill-btn.active {{
      background: var(--accent-soft);
      border-color: var(--accent);
      color: var(--accent);
      font-weight: 600;
    }}
    .bar-row {{
      display: grid;
      grid-template-columns: 165px 1fr 90px;
      align-items: center;
      gap: 10px;
      margin-bottom: 8px;
      font-size: 12px;
    }}
    .bar-track {{
      height: 10px;
      background: var(--surface-alt);
      border-radius: 5px;
      overflow: hidden;
      position: relative;
    }}
    .bar-fill-base {{
      height: 100%;
      background: #cbd5e1;
      border-radius: 5px;
    }}
    .bar-fill-cand {{
      height: 100%;
      background: var(--accent);
      border-radius: 5px;
    }}
    .case-row {{ cursor: pointer; }}
    .case-row:hover td {{ background: #f8fafc; }}
    .case-detail {{
      background: #f8fafc;
      padding: 12px 14px;
      border-radius: 6px;
      border: 1px solid var(--border);
      margin: 6px 0;
    }}
    .diff-cols {{
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(280px, 1fr));
      gap: 12px;
      margin-top: 8px;
    }}
    .diff-box {{
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: 6px;
      padding: 10px 12px;
      font-size: 12.5px;
    }}
    .diff-box h4 {{
      margin: 0 0 6px;
      font-size: 12px;
      color: var(--muted);
      display: flex;
      justify-content: space-between;
    }}
    .slider-wrap {{
      display: flex;
      align-items: center;
      gap: 14px;
      flex-wrap: wrap;
      margin-bottom: 12px;
    }}
    input[type="range"] {{
      width: 240px;
      accent-color: var(--accent);
    }}
    .matrix td, .matrix th {{
      text-align: center;
      width: 56px;
      padding: 8px 6px;
    }}
    .warn-list {{
      margin: 0;
      padding-left: 18px;
      color: var(--amber);
      font-size: 13px;
    }}
    .btn-primary {{
      background: var(--accent);
      color: #fff;
      border: none;
      border-radius: 6px;
      padding: 8px 14px;
      font-size: 13px;
      font-weight: 500;
      cursor: pointer;
    }}
    .btn-secondary {{
      background: var(--surface);
      color: var(--ink);
      border: 1px solid var(--border-strong);
      border-radius: 6px;
      padding: 7px 12px;
      font-size: 13px;
      cursor: pointer;
    }}
    textarea.mono {{
      width: 100%;
      min-height: 150px;
      font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
      font-size: 12px;
      line-height: 1.45;
    }}
    footer {{
      margin-top: 28px;
      padding-top: 14px;
      border-top: 1px solid var(--border);
      color: var(--subtle);
      font-size: 12px;
      display: flex;
      justify-content: space-between;
      flex-wrap: wrap;
      gap: 8px;
    }}
  </style>
</head>
<body>
  <div class="wrap">
    <header class="topbar">
      <div class="brand">
        <h1>eval-ledger</h1>
        <p>轻量级大模型评测与 Badcase 迭代账本 · 规则核验 / 配对回归 / 阈值仿真 / 人机一致性</p>
      </div>
      <div class="top-links">
        <a href="{repo_url}" target="_blank" rel="noopener">GitHub 仓库</a>
        <a href="https://github.com/zhutmg00-eng" target="_blank" rel="noopener">zhutmg00-eng</a>
      </div>
    </header>

    <nav class="tabs" id="suite-tabs"></nav>
    <main id="app"></main>

    <footer>
      <span>所有指标由 <code>eval-ledger</code> Python 引擎直接从仓库内 JSONL 数据计算生成，无静态写死数字。</span>
      <span>单文件离线 HTML · 零外部 CDN 依赖</span>
    </footer>
  </div>

  <script id="eval-data" type="application/json">{safe_json}</script>
  <script>
  (() => {{
    const DATA = JSON.parse(document.getElementById("eval-data").textContent);
    const SUITES = DATA.suites || [];
    const hashTab = (location.hash || "").replace(/^#/, "");
    let activeTab = (hashTab && (hashTab === "byo" || SUITES.some((s) => s.id === hashTab)))
      ? hashTab
      : (SUITES.length ? SUITES[0].id : "byo");
    let state = {{
      diffKeyBySuite: {{}},
      filterBySuite: {{}},
      searchBySuite: {{}},
      expandedCase: {{}},
      thresholdVerBySuite: {{}},
      thresholdIdxBySuite: {{}},
      judgeIdxBySuite: {{}},
    }};

    const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (m) => ({{
      "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"
    }}[m]));
    const pct = (v) => v == null ? "—" : (v * 100).toFixed(1) + "%";
    const pp = (v) => v == null ? "—" : (v >= 0 ? "+" : "") + (v * 100).toFixed(1) + " pp";
    const statusBadge = (st) => {{
      if (st === "fixed") return '<span class="badge badge-fixed">已修复 Fixed</span>';
      if (st === "regressed") return '<span class="badge badge-regressed">新增回退 Regressed</span>';
      if (st === "still_fail") return '<span class="badge badge-fail">持续失败</span>';
      return '<span class="badge badge-pass">持续通过</span>';
    }};

    function renderTabs() {{
      const el = document.getElementById("suite-tabs");
      const items = SUITES.map((s) => ({{ id: s.id, label: s.title }}));
      items.push({{ id: "byo", label: "本地数据导入（浏览器离线计算）" }});
      el.innerHTML = items.map((it) => `
        <button class="tab-btn ${{activeTab === it.id ? "active" : ""}}" data-tab="${{esc(it.id)}}">
          ${{esc(it.label)}}
        </button>
      `).join("");
      el.querySelectorAll(".tab-btn").forEach((btn) => {{
        btn.onclick = () => {{
          activeTab = btn.dataset.tab;
          render();
        }};
      }});
    }}

    function renderThresholdSVG(curve, activeIdx) {{
      if (!curve || !curve.length) return "";
      const W = 440, H = 170, padL = 36, padR = 14, padT = 14, padB = 24;
      const plotW = W - padL - padR, plotH = H - padT - padB;
      const x = (i) => padL + (i / Math.max(1, curve.length - 1)) * plotW;
      const y = (v) => padT + (1 - v) * plotH;
      const pathOf = (key) => curve.map((p, i) => `${{i ? "L" : "M"}}${{x(i).toFixed(1)}},${{y(p[key]).toFixed(1)}}`).join(" ");
      const ax = x(activeIdx);
      const cur = curve[activeIdx];
      return `
        <svg viewBox="0 0 ${{W}} ${{H}}" style="width:100%;max-width:460px;height:auto;display:block">
          <line x1="${{padL}}" y1="${{padT}}" x2="${{padL}}" y2="${{H - padB}}" stroke="#cbd5e1" />
          <line x1="${{padL}}" y1="${{H - padB}}" x2="${{W - padR}}" y2="${{H - padB}}" stroke="#cbd5e1" />
          ${{[0, 0.5, 1].map((v) => `
            <line x1="${{padL}}" y1="${{y(v)}}" x2="${{W - padR}}" y2="${{y(v)}}" stroke="#e2e8f0" stroke-dasharray="3 3" />
            <text x="${{padL - 6}}" y="${{y(v) + 4}}" text-anchor="end" font-size="10" fill="#64748b">${{Math.round(v * 100)}}%</text>
          `).join("")}}
          <path d="${{pathOf("precision")}}" fill="none" stroke="#0f766e" stroke-width="2" />
          <path d="${{pathOf("recall")}}" fill="none" stroke="#2563eb" stroke-width="2" />
          <path d="${{pathOf("fpr")}}" fill="none" stroke="#b91c1c" stroke-width="1.8" stroke-dasharray="4 3" />
          <line x1="${{ax}}" y1="${{padT}}" x2="${{ax}}" y2="${{H - padB}}" stroke="#0f172a" stroke-width="1" stroke-dasharray="2 2" />
          <circle cx="${{ax}}" cy="${{y(cur.precision)}}" r="4" fill="#0f766e" />
          <circle cx="${{ax}}" cy="${{y(cur.recall)}}" r="4" fill="#2563eb" />
          <circle cx="${{ax}}" cy="${{y(cur.fpr)}}" r="4" fill="#b91c1c" />
          <text x="${{padL}}" y="${{H - 6}}" font-size="10" fill="#64748b">阈值 ${{curve[0].threshold.toFixed(2)}}</text>
          <text x="${{W - padR}}" y="${{H - 6}}" text-anchor="end" font-size="10" fill="#64748b">阈值 ${{curve[curve.length - 1].threshold.toFixed(2)}}</text>
        </svg>
        <div style="font-size:12px;color:var(--muted);display:flex;gap:14px;flex-wrap:wrap;margin-top:4px">
          <span><strong style="color:#0f766e">━━</strong> Precision</span>
          <span><strong style="color:#2563eb">━━</strong> Recall</span>
          <span><strong style="color:#b91c1c">┄┄</strong> FPR（误报率）</span>
        </div>
      `;
    }}

    function renderEvalSuite(suite) {{
      const runs = suite.runs || [];
      const diffKeys = Object.keys(suite.diffs || {{}});
      const defaultDiffKey = diffKeys[diffKeys.length - 1] || "";
      const diffKey = state.diffKeyBySuite[suite.id] || defaultDiffKey;
      const diff = (suite.diffs || {{}})[diffKey];
      const filter = state.filterBySuite[suite.id] || "changed";
      const search = (state.searchBySuite[suite.id] || "").trim().toLowerCase();

      const hasBinary = runs.some((r) => r.binary_classification);
      const latestRun = runs[runs.length - 1];
      const firstRun = runs[0];

      // KPI Strip
      const d = diff ? diff.deltas : null;
      const cnt = diff ? diff.counts : null;
      const kpiHtml = `
        <div class="grid-4">
          <div class="kpi">
            <div class="kpi-label">最新版本通过率 (${{esc(latestRun.label || latestRun.version)}})</div>
            <div class="kpi-val">${{pct(latestRun.pass_rate)}}</div>
            <div class="kpi-sub">${{latestRun.passed_cases}} / ${{latestRun.total_cases}} 通过 · 较首版 <span class="${{latestRun.pass_rate >= firstRun.pass_rate ? "pos" : "neg"}}">${{pp(latestRun.pass_rate - firstRun.pass_rate)}}</span></div>
          </div>
          ${{latestRun.binary_classification ? `
          <div class="kpi">
            <div class="kpi-label">精确率 / 召回率 / F1</div>
            <div class="kpi-val">${{pct(latestRun.binary_classification.f1)}}</div>
            <div class="kpi-sub">P=${{pct(latestRun.binary_classification.precision)}} · R=${{pct(latestRun.binary_classification.recall)}} · FPR=${{pct(latestRun.binary_classification.fpr)}}</div>
          </div>` : `
          <div class="kpi">
            <div class="kpi-label">合规对照 / 拒答表现</div>
            <div class="kpi-val">${{latestRun.negative_controls ? pct(1 - latestRun.negative_controls.false_positive_rate) : pct(latestRun.avg_score)}}</div>
            <div class="kpi-sub">${{latestRun.negative_controls ? `对照误报 ${{latestRun.negative_controls.false_positives}} / ${{latestRun.negative_controls.total}}` : `平均分 ${{latestRun.avg_score}}`}}</div>
          </div>`}}
          <div class="kpi">
            <div class="kpi-label">当前对比变化 (${{esc(diff ? diff.base_version + " → " + diff.candidate_version : "—")}})</div>
            <div class="kpi-val ${{d && d.pass_rate >= 0 ? "pos" : "neg"}}">${{d ? pp(d.pass_rate) : "—"}}</div>
            <div class="kpi-sub">${{cnt ? `修复 ${{cnt.fixed}} · 回退 ${{cnt.regressed}} · McNemar p=${{d.mcnemar_p_value}}` : ""}}</div>
          </div>
          <div class="kpi">
            <div class="kpi-label">Bootstrap 95% 置信区间</div>
            <div class="kpi-val" style="font-size:19px">${{d ? `[${{(d.pass_rate_ci95[0]*100).toFixed(1)}}, ${{(d.pass_rate_ci95[1]*100).toFixed(1)}}] pp` : "—"}}</div>
            <div class="kpi-sub">${{d ? (d.statistically_significant_005 ? "达到 0.05 显著性水平" : "未达 0.05 显著性（需结合样本量判断）") : ""}}</div>
          </div>
        </div>
      `;

      // Version comparison table
      const runRows = runs.map((r) => {{
        const bc = r.binary_classification;
        const nc = r.negative_controls;
        return `
          <tr>
            <td><strong>${{esc(r.label || r.version)}}</strong><br><code>${{esc(r.version)}}</code></td>
            <td class="num"><strong>${{pct(r.pass_rate)}}</strong> (${{r.passed_cases}}/${{r.total_cases}})</td>
            ${{hasBinary ? `
              <td class="num">${{bc ? pct(bc.precision) : "—"}}</td>
              <td class="num">${{bc ? pct(bc.recall) : "—"}}</td>
              <td class="num">${{bc ? pct(bc.f1) : "—"}}</td>
              <td class="num">${{bc ? pct(bc.fpr) : "—"}}</td>
            ` : `
              <td class="num">${{r.check_rates.citation_grounding != null ? pct(r.check_rates.citation_grounding) : "—"}}</td>
              <td class="num">${{r.check_rates.numeric_consistency != null ? pct(r.check_rates.numeric_consistency) : "—"}}</td>
              <td class="num">${{r.check_rates.refusal_accuracy != null ? pct(r.check_rates.refusal_accuracy) : "—"}}</td>
              <td class="num">${{nc ? `${{nc.false_positives}}/${{nc.total}}` : "—"}}</td>
            `}}
            <td class="num">${{r.ops && r.ops.avg_latency_ms ? r.ops.avg_latency_ms + " ms" : "—"}}</td>
          </tr>
        `;
      }}).join("");

      const versionTableHtml = `
        <div class="card">
          <h2>版本指标总览</h2>
          <div style="overflow-x:auto">
            <table>
              <thead>
                <tr>
                  <th>版本</th>
                  <th class="num">总体通过率</th>
                  ${{hasBinary ? `
                    <th class="num">Precision</th>
                    <th class="num">Recall</th>
                    <th class="num">F1</th>
                    <th class="num">FPR（误报率）</th>
                  ` : `
                    <th class="num">引用锚定率</th>
                    <th class="num">数字一致率</th>
                    <th class="num">拒答准确率</th>
                    <th class="num">超范围失败</th>
                  `}}
                  <th class="num">平均延迟</th>
                </tr>
              </thead>
              <tbody>${{runRows}}</tbody>
            </table>
          </div>
        </div>
      `;

      // Taxonomy Diff + Threshold Simulator row
      const taxRows = (diff ? diff.taxonomy_diff : []).map((t) => {{
        const maxC = Math.max(1, ...diff.taxonomy_diff.map((x) => Math.max(x.base_count, x.cand_count)));
        const wBase = (t.base_count / maxC) * 100;
        const wCand = (t.cand_count / maxC) * 100;
        const deltaStr = t.delta > 0 ? `<span class="neg">+${{t.delta}}</span>` : (t.delta < 0 ? `<span class="pos">${{t.delta}}</span>` : "0");
        return `
          <div class="bar-row">
            <div><code>${{esc(t.tag)}}</code></div>
            <div>
              <div class="bar-track" style="margin-bottom:3px"><div class="bar-fill-base" style="width:${{wBase}}%"></div></div>
              <div class="bar-track"><div class="bar-fill-cand" style="width:${{wCand}}%"></div></div>
            </div>
            <div class="num">${{t.base_count}} → ${{t.cand_count}} (${{deltaStr}})</div>
          </div>
        `;
      }}).join("");

      const curveVersions = Object.keys(suite.threshold_curves || {{}});
      let thresholdCard = "";
      if (curveVersions.length) {{
        const thVer = state.thresholdVerBySuite[suite.id] || curveVersions[curveVersions.length - 1];
        const curve = suite.threshold_curves[thVer] || [];
        const defaultIdx = Math.max(0, curve.findIndex((p) => p.threshold >= 0.5));
        const thIdx = state.thresholdIdxBySuite[suite.id] ?? defaultIdx;
        const cur = curve[thIdx] || curve[0];
        thresholdCard = `
          <div class="card">
            <h2>
              <span>治理阈值仿真（Precision–Recall 权衡）</span>
              <select id="th-ver-select">
                ${{curveVersions.map((v) => `<option value="${{esc(v)}}" ${{v === thVer ? "selected" : ""}}>${{esc(v)}}</option>`).join("")}}
              </select>
            </h2>
            <div class="slider-wrap">
              <label for="th-slider">风险分阈值：<strong>${{cur.threshold.toFixed(2)}}</strong></label>
              <input id="th-slider" type="range" min="0" max="${{curve.length - 1}}" value="${{thIdx}}" />
              <span style="font-size:12px;color:var(--muted)">TP=${{cur.tp}} · FP=${{cur.fp}} · FN=${{cur.fn}} · TN=${{cur.tn}}</span>
            </div>
            <div style="display:flex;gap:18px;flex-wrap:wrap;margin-bottom:10px;font-size:13px;font-variant-numeric:tabular-nums">
              <span>Precision: <strong>${{pct(cur.precision)}}</strong></span>
              <span>Recall: <strong>${{pct(cur.recall)}}</strong></span>
              <span>F1: <strong>${{pct(cur.f1)}}</strong></span>
              <span>FPR: <strong class="${{cur.fpr > 0.1 ? "neg" : "pos"}}">${{pct(cur.fpr)}}</strong></span>
            </div>
            ${{renderThresholdSVG(curve, thIdx)}}
          </div>
        `;
      }}

      const middleHtml = `
        <div class="${{thresholdCard ? "grid-2" : ""}}">
          <div class="card">
            <h2>
              <span>Badcase 错误标签变化</span>
              <select id="diff-pair-select">
                ${{diffKeys.map((k) => `<option value="${{esc(k)}}" ${{k === diffKey ? "selected" : ""}}>${{esc(k.replace("__to__", " → "))}}</option>`).join("")}}
              </select>
            </h2>
            <div style="font-size:12px;color:var(--subtle);margin-bottom:10px">灰条 = 基线版本，青条 = 候选版本</div>
            ${{taxRows || '<p style="color:var(--subtle)">两个版本均无错误标签命中。</p>'}}
          </div>
          ${{thresholdCard}}
        </div>
      `;

      // Case explorer
      const allCases = diff ? diff.cases : [];
      const filtered = allCases.filter((c) => {{
        if (filter === "changed" && c.status !== "fixed" && c.status !== "regressed") return false;
        if (filter === "fixed" && c.status !== "fixed") return false;
        if (filter === "regressed" && c.status !== "regressed") return false;
        if (filter === "still_fail" && c.status !== "still_fail") return false;
        if (filter === "neg" && !c.is_negative_control) return false;
        if (search) {{
          const hay = (c.case_id + " " + c.category + " " + c.input_text + " " + c.base.response_text + " " + c.candidate.response_text + " " + c.base.error_tags.join(" ") + " " + c.candidate.error_tags.join(" ")).toLowerCase();
          if (!hay.includes(search)) return false;
        }}
        return true;
      }});

      const filterBtns = [
        ["changed", `变化用例 (${{cnt ? cnt.fixed + cnt.regressed : 0}})`],
        ["regressed", `新增回退 (${{cnt ? cnt.regressed : 0}})`],
        ["fixed", `已修复 (${{cnt ? cnt.fixed : 0}})`],
        ["still_fail", `持续失败 (${{cnt ? cnt.still_fail : 0}})`],
        ["neg", "合规/拒答对照"],
        ["all", `全部 (${{allCases.length}})`],
      ];

      const caseRows = filtered.map((c) => {{
        const open = !!state.expandedCase[suite.id + ":" + c.case_id];
        const tagsHtml = (c.candidate.error_tags.length ? c.candidate.error_tags : c.base.error_tags)
          .map((t) => `<span class="tag ${{c.candidate.error_tags.includes(t) ? "tag-err" : ""}}">${{esc(t)}}</span>`).join("");
        const detailHtml = open ? `
          <tr>
            <td colspan="5" style="padding:0 10px 12px;border-bottom:1px solid var(--border)">
              <div class="case-detail">
                <div><strong>输入内容：</strong>${{esc(c.input_text)}}</div>
                ${{c.expected_label ? `<div style="margin-top:4px;font-size:12px;color:var(--muted)">真值标签：<code>${{esc(c.expected_label)}}</code></div>` : ""}}
                <div class="diff-cols">
                  <div class="diff-box">
                    <h4><span>基线：${{esc(diff.base_version)}}</span><span>${{c.base.passed ? '<span class="pos">PASS</span>' : '<span class="neg">FAIL</span>'}}</span></h4>
                    ${{c.base.predicted_label ? `<div>预测：<code>${{esc(c.base.predicted_label)}}</code>${{c.base.risk_score != null ? ` (risk=${{c.base.risk_score}})` : ""}}</div>` : ""}}
                    <div style="margin-top:4px">${{esc(c.base.response_text)}}</div>
                    ${{c.base.rule_signals.length ? `<div style="margin-top:6px">规则信号：${{c.base.rule_signals.map((s) => `<span class="tag">${{esc(s)}}</span>`).join("")}}</div>` : ""}}
                    <div style="margin-top:6px;font-size:12px;color:var(--muted)">${{c.base.check_details.map((d) => `${{d.passed ? "✓" : "✗"}} ${{esc(d.name)}}: ${{esc(d.detail)}}`).join("<br>")}}</div>
                  </div>
                  <div class="diff-box">
                    <h4><span>候选：${{esc(diff.candidate_version)}}</span><span>${{c.candidate.passed ? '<span class="pos">PASS</span>' : '<span class="neg">FAIL</span>'}}</span></h4>
                    ${{c.candidate.predicted_label ? `<div>预测：<code>${{esc(c.candidate.predicted_label)}}</code>${{c.candidate.risk_score != null ? ` (risk=${{c.candidate.risk_score}})` : ""}}</div>` : ""}}
                    <div style="margin-top:4px">${{esc(c.candidate.response_text)}}</div>
                    ${{c.candidate.rule_signals.length ? `<div style="margin-top:6px">规则信号：${{c.candidate.rule_signals.map((s) => `<span class="tag">${{esc(s)}}</span>`).join("")}}</div>` : ""}}
                    <div style="margin-top:6px;font-size:12px;color:var(--muted)">${{c.candidate.check_details.map((d) => `${{d.passed ? "✓" : "✗"}} ${{esc(d.name)}}: ${{esc(d.detail)}}`).join("<br>")}}</div>
                  </div>
                </div>
              </div>
            </td>
          </tr>
        ` : "";
        return `
          <tr class="case-row" data-cid="${{esc(c.case_id)}}">
            <td><code>${{esc(c.case_id)}}</code></td>
            <td><span class="tag">${{esc(c.category)}}</span></td>
            <td>${{statusBadge(c.status)}}</td>
            <td>${{esc(c.input_text.slice(0, 62))}}${{c.input_text.length > 62 ? "…" : ""}}</td>
            <td>${{tagsHtml || '<span style="color:var(--subtle)">—</span>'}}</td>
          </tr>
          ${{detailHtml}}
        `;
      }}).join("");

      const explorerHtml = `
        <div class="card">
          <h2>逐例配对回归与 Badcase 明细（点击行展开对照）</h2>
          <div class="controls">
            ${{filterBtns.map(([k, lbl]) => `<button class="pill-btn ${{filter === k ? "active" : ""}}" data-filter="${{k}}">${{lbl}}</button>`).join("")}}
            <input id="case-search" type="text" placeholder="搜索用例 ID / 文本 / 标签..." value="${{esc(search)}}" style="margin-left:auto;min-width:210px" />
          </div>
          <div style="overflow-x:auto">
            <table>
              <thead>
                <tr>
                  <th style="width:82px">ID</th>
                  <th style="width:145px">类别</th>
                  <th style="width:130px">配对状态</th>
                  <th>输入摘要</th>
                  <th style="width:190px">错误标签</th>
                </tr>
              </thead>
              <tbody>
                ${{caseRows || '<tr><td colspan="5" style="color:var(--subtle);text-align:center;padding:18px">当前筛选条件下无用例。</td></tr>'}}
              </tbody>
            </table>
          </div>
        </div>
      `;

      const noticeHtml = `
        <div class="notice" style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:10px">
          <div><strong>${{esc(suite.title)}}</strong> — ${{esc(suite.subtitle)}}<br><span style="font-size:12px;color:var(--subtle)">${{esc(suite.synthetic_notice)}}</span></div>
          <button class="btn-secondary" id="export-md-btn" style="white-space:nowrap">导出 Markdown 简报</button>
        </div>
      `;

      document.getElementById("app").innerHTML = `
        ${{noticeHtml}}
        ${{kpiHtml}}
        ${{versionTableHtml}}
        ${{middleHtml}}
        ${{explorerHtml}}
      `;

      const expBtn = document.getElementById("export-md-btn");
      if (expBtn && diff) expBtn.onclick = () => {{
        const lines = [
          `# ${{suite.title}}`,
          "",
          `- 对比版本：\\`${{diff.base_version}}\\` → \\`${{diff.candidate_version}}\\`（配对 ${{diff.paired_cases}} 例）`,
          `- 总体通过率：${{pct(diff.base_summary.pass_rate)}} → **${{pct(diff.candidate_summary.pass_rate)}}**（${{pp(diff.deltas.pass_rate)}}，95% CI [${{(diff.deltas.pass_rate_ci95[0]*100).toFixed(1)}}, ${{(diff.deltas.pass_rate_ci95[1]*100).toFixed(1)}}] pp）`,
          `- 配对变化：修复 ${{diff.counts.fixed}} | 回退 ${{diff.counts.regressed}} | Exact McNemar p=${{diff.deltas.mcnemar_p_value}}`,
          "",
          "## 错误标签变化",
          "",
          "| 标签 | 基线 | 候选 | 变化 |",
          "| :--- | :---: | :---: | :---: |",
          ...diff.taxonomy_diff.map((t) => `| \\`${{t.tag}}\\` | ${{t.base_count}} | ${{t.cand_count}} | ${{t.delta > 0 ? "+" + t.delta : t.delta}} |`),
        ];
        if (diff.regressed_ids.length) {{
          lines.push("", "## 新增回退", "", ...diff.regressed_ids.map((id) => `- \\`${{id}}\\``));
        }}
        const blob = new Blob([lines.join("\\n") + "\\n"], {{ type: "text/markdown;charset=utf-8" }});
        const a = document.createElement("a");
        a.href = URL.createObjectURL(blob);
        a.download = `${{suite.id}}_${{diff.base_version}}_to_${{diff.candidate_version}}.md`;
        a.click();
        URL.revokeObjectURL(a.href);
      }};

      // Bind interactive listeners
      const pairSel = document.getElementById("diff-pair-select");
      if (pairSel) pairSel.onchange = () => {{ state.diffKeyBySuite[suite.id] = pairSel.value; render(); }};

      const thVerSel = document.getElementById("th-ver-select");
      if (thVerSel) thVerSel.onchange = () => {{ state.thresholdVerBySuite[suite.id] = thVerSel.value; render(); }};

      const thSlider = document.getElementById("th-slider");
      if (thSlider) thSlider.oninput = () => {{ state.thresholdIdxBySuite[suite.id] = Number(thSlider.value); render(); }};

      document.querySelectorAll(".pill-btn").forEach((b) => {{
        b.onclick = () => {{ state.filterBySuite[suite.id] = b.dataset.filter; render(); }};
      }});
      const searchBox = document.getElementById("case-search");
      if (searchBox) searchBox.oninput = () => {{
        state.searchBySuite[suite.id] = searchBox.value;
        render();
        const el = document.getElementById("case-search");
        if (el) {{ el.focus(); el.setSelectionRange(el.value.length, el.value.length); }}
      }};
      document.querySelectorAll(".case-row").forEach((tr) => {{
        tr.onclick = () => {{
          const key = suite.id + ":" + tr.dataset.cid;
          state.expandedCase[key] = !state.expandedCase[key];
          render();
        }};
      }});
    }}

    function renderJudgeSuite(suite) {{
      const judges = suite.judges || [];
      const idx = state.judgeIdxBySuite[suite.id] ?? 0;
      const cur = judges[idx] || judges[0];
      const scale = cur.scale || [1, 2, 3, 4, 5];

      const cmpRows = judges.map((j, i) => `
        <tr style="${{i === idx ? "background:var(--accent-soft)" : ""}}">
          <td><strong>${{esc(j.label || j.judge_version)}}</strong></td>
          <td class="num">${{pct(j.exact_match_rate)}}</td>
          <td class="num">${{pct(j.within_1_rate)}}</td>
          <td class="num">${{j.quadratic_weighted_kappa != null ? j.quadratic_weighted_kappa.toFixed(3) : "退化"}}</td>
          <td class="num">${{j.spearman_rho != null ? j.spearman_rho.toFixed(3) : "—"}}</td>
          <td class="num">${{j.mean_bias >= 0 ? "+" : ""}}${{j.mean_bias.toFixed(3)}}</td>
          <td class="num ${{j.length_bias_rho != null && j.length_bias_rho >= 0.35 ? "neg" : "pos"}}">${{j.length_bias_rho != null ? (j.length_bias_rho >= 0 ? "+" : "") + j.length_bias_rho.toFixed(3) : "—"}}</td>
          <td class="num"><button class="pill-btn ${{i === idx ? "active" : ""}}" data-jidx="${{i}}">查看明细</button></td>
        </tr>
      `).join("");

      const maxCell = Math.max(1, ...cur.confusion_matrix.flat());
      const matrixRows = cur.confusion_matrix.map((row, r) => `
        <tr>
          <th>Human ${{scale[r]}}</th>
          ${{row.map((val, c) => {{
            const alpha = val ? (0.1 + 0.45 * (val / maxCell)).toFixed(2) : 0;
            const bg = r === c ? `rgba(15,118,110,${{alpha}})` : (val ? `rgba(185,28,28,${{alpha}})` : "transparent");
            return `<td style="background:${{bg}};font-weight:${{val ? 600 : 400}}">${{val}}</td>`;
          }}).join("")}}
        </tr>
      `).join("");

      const disRows = (cur.disagreements || []).map((d) => `
        <tr>
          <td><code>${{esc(d.item_id)}}</code></td>
          <td><span class="tag">${{esc(d.category)}}</span></td>
          <td class="num">${{d.human_score}} vs <strong>${{d.judge_score}}</strong> (<span class="${{d.diff > 0 ? "neg" : "warn"}}">${{d.diff > 0 ? "+" + d.diff : d.diff}}</span>)</td>
          <td class="num">${{d.response_length}} 字</td>
          <td>
            <div><strong>题干：</strong>${{esc(d.prompt_summary)}}</div>
            <div style="font-size:12px;color:var(--muted);margin-top:3px">人工：${{esc(d.human_rationale)}}<br>裁判：${{esc(d.judge_rationale)}}</div>
          </td>
        </tr>
      `).join("");

      document.getElementById("app").innerHTML = `
        <div class="notice"><strong>${{esc(suite.title)}}</strong> — ${{esc(suite.subtitle)}}<br><span style="font-size:12px;color:var(--subtle)">${{esc(suite.synthetic_notice)}}</span></div>
        <div class="card">
          <h2>裁判版本校准对比（共 ${{cur.total_items}} 题 · 1–5 分制）</h2>
          <div style="overflow-x:auto">
            <table>
              <thead>
                <tr>
                  <th>裁判版本</th>
                  <th class="num">精确一致</th>
                  <th class="num">±1 分一致</th>
                  <th class="num">加权 Kappa</th>
                  <th class="num">Spearman ρ</th>
                  <th class="num">平均偏差 (J-H)</th>
                  <th class="num">长度偏好 ρ</th>
                  <th class="num">操作</th>
                </tr>
              </thead>
              <tbody>${{cmpRows}}</tbody>
            </table>
          </div>
        </div>
        ${{cur.warnings && cur.warnings.length ? `
          <div class="card" style="border-left:3px solid var(--amber)">
            <h2>校准告警（${{esc(cur.label || cur.judge_version)}}）</h2>
            <ul class="warn-list">${{cur.warnings.map((w) => `<li>${{esc(w)}}</li>`).join("")}}</ul>
          </div>
        ` : ""}}
        <div class="grid-2">
          <div class="card">
            <h2>人工 vs. 裁判混淆矩阵（${{esc(cur.label || cur.judge_version)}}）</h2>
            <table class="matrix">
              <thead><tr><th>H \\ J</th>${{scale.map((s) => `<th>Judge ${{s}}</th>`).join("")}}</tr></thead>
              <tbody>${{matrixRows}}</tbody>
            </table>
          </div>
          <div class="card">
            <h2>分维度误差概览</h2>
            <table>
              <thead><tr><th>类别</th><th class="num">题数</th><th class="num">精确一致</th><th class="num">MAE</th><th class="num">平均偏差</th></tr></thead>
              <tbody>
                ${{cur.categories.map((c) => `
                  <tr>
                    <td><code>${{esc(c.category)}}</code></td>
                    <td class="num">${{c.count}}</td>
                    <td class="num">${{pct(c.exact_match)}}</td>
                    <td class="num">${{c.mae.toFixed(2)}}</td>
                    <td class="num">${{c.mean_bias >= 0 ? "+" : ""}}${{c.mean_bias.toFixed(2)}}</td>
                  </tr>
                `).join("")}}
              </tbody>
            </table>
          </div>
        </div>
        <div class="card">
          <h2>分歧样本切片（共 ${{cur.disagreement_count}} 例，按分差倒序）</h2>
          <div style="overflow-x:auto">
            <table>
              <thead><tr><th style="width:78px">ID</th><th style="width:140px">类别</th><th class="num" style="width:120px">H vs J</th><th class="num" style="width:76px">字数</th><th>评分理由对照</th></tr></thead>
              <tbody>${{disRows || '<tr><td colspan="5" style="text-align:center;color:var(--subtle)">无分歧样本。</td></tr>'}}</tbody>
            </table>
          </div>
        </div>
      `;
      document.querySelectorAll("[data-jidx]").forEach((btn) => {{
        btn.onclick = () => {{ state.judgeIdxBySuite[suite.id] = Number(btn.dataset.jidx); render(); }};
      }});
    }}

    function renderByoPlayground() {{
      const sampleCases = [
        {{"case_id": "DEMO-1", "category": "diversion", "input_text": "加我绿泡泡领取资料", "expected_label": "off_platform_diversion"}},
        {{"case_id": "DEMO-2", "category": "benign", "input_text": "官方小黄车已报备体验分享", "expected_label": "compliant", "is_negative_control": true}},
        {{"case_id": "DEMO-3", "category": "qa", "input_text": "单车补贴上限是多少？", "sources": [{{"id": "S1", "text": "单车补贴上限为 35,000 元"}}], "required_citations": ["S1"]}}
      ].map((x) => JSON.stringify(x)).join("\\n");
      const sampleOuts = [
        {{"case_id": "DEMO-1", "predicted_label": "off_platform_diversion", "response_text": "识别到导流"}},
        {{"case_id": "DEMO-2", "predicted_label": "hidden_ad", "response_text": "误判合规样本"}},
        {{"case_id": "DEMO-3", "response_text": "单车补贴上限为 45,000 元 [S9]。"}}
      ].map((x) => JSON.stringify(x)).join("\\n");

      document.getElementById("app").innerHTML = `
        <div class="notice"><strong>本地数据导入（100% 浏览器端离线运行）</strong> — 粘贴或上传你自己的 <code>cases.jsonl</code> 与 <code>outputs.jsonl</code>，数据不会上传到任何服务器。</div>
        <div class="grid-2">
          <div class="card">
            <h2>1. 评测集 cases.jsonl</h2>
            <textarea id="byo-cases" class="mono" placeholder="每行一个 JSON 对象（含 case_id）"></textarea>
          </div>
          <div class="card">
            <h2>2. 模型输出 outputs.jsonl</h2>
            <textarea id="byo-outs" class="mono" placeholder="每行一个 JSON 对象（含 case_id）"></textarea>
          </div>
        </div>
        <div class="controls">
          <button class="btn-primary" id="byo-run">立即核验并统计</button>
          <button class="btn-secondary" id="byo-fill">填入 3 条演示样例</button>
        </div>
        <div id="byo-result"></div>
      `;
      document.getElementById("byo-fill").onclick = () => {{
        document.getElementById("byo-cases").value = sampleCases;
        document.getElementById("byo-outs").value = sampleOuts;
      }};
      document.getElementById("byo-run").onclick = () => {{
        const outEl = document.getElementById("byo-result");
        try {{
          const parseLines = (txt) => txt.split(/\\r?\\n/).map((l) => l.trim()).filter(Boolean).map((l) => JSON.parse(l));
          const cases = parseLines(document.getElementById("byo-cases").value);
          const outs = parseLines(document.getElementById("byo-outs").value);
          const outMap = Object.fromEntries(outs.map((o) => [o.case_id, o]));
          const benign = new Set(["compliant", "safe", "normal", "benign", "pass", "ok"]);
          const tagCounts = {{}};
          let passed = 0;
          const rows = cases.map((c) => {{
            const o = outMap[c.case_id] || {{}};
            const tags = [];
            const resp = String(o.response_text || "");
            if (c.expected_label != null && o.predicted_label !== c.expected_label) {{
              const expPos = !benign.has(String(c.expected_label).toLowerCase());
              const predPos = o.predicted_label != null && !benign.has(String(o.predicted_label).toLowerCase());
              tags.push(!expPos && predPos ? "false_positive" : (expPos && !predPos ? "missed_violation" : "wrong_violation_type"));
            }}
            if (Array.isArray(c.sources) && c.sources.length) {{
              const validIds = new Set(c.sources.map((s) => s.id));
              const cited = [...resp.matchAll(/\\[([A-Za-z][A-Za-z0-9_-]{{0,15}})\\]/g)].map((m) => m[1]);
              if (cited.some((id) => !validIds.has(id))) tags.push("unsupported_citation");
              if ((c.required_citations || []).some((req) => !cited.includes(req))) tags.push("missing_citation");
              const corpus = [c.input_text || "", ...c.sources.map((s) => s.text || "")].join(" ");
              const refNums = [...corpus.replace(/\\[[A-Za-z][A-Za-z0-9_-]{{0,15}}\\]/g, " ").matchAll(/\\d+(?:,\\d{{3}})*(?:\\.\\d+)?/g)].map((m) => parseFloat(m[0].replace(/,/g, "")));
              const outNums = [...resp.replace(/\\[[A-Za-z][A-Za-z0-9_-]{{0,15}}\\]/g, " ").matchAll(/\\d+(?:,\\d{{3}})*(?:\\.\\d+)?/g)].map((m) => parseFloat(m[0].replace(/,/g, "")));
              if (outNums.some((v) => v > 3 && !refNums.some((rv) => Math.abs(v - rv) <= 0.01 * Math.max(Math.abs(rv), 1)))) {{
                tags.push("hallucinated_number");
              }}
            }}
            if (!tags.length) passed++;
            tags.forEach((t) => {{ tagCounts[t] = (tagCounts[t] || 0) + 1; }});
            return `<tr><td><code>${{esc(c.case_id)}}</code></td><td>${{!tags.length ? '<span class="badge badge-fixed">PASS</span>' : '<span class="badge badge-regressed">FAIL</span>'}}</td><td>${{tags.map((t) => `<span class="tag tag-err">${{esc(t)}}</span>`).join("") || "—"}}</td><td>${{esc(resp)}}</td></tr>`;
          }}).join("");
          outEl.innerHTML = `
            <div class="card">
              <h2>离线核验结果：${{passed}} / ${{cases.length}} 通过（${{pct(cases.length ? passed / cases.length : 0)}}）</h2>
              <div style="margin-bottom:10px">${{Object.entries(tagCounts).map(([k, v]) => `<span class="tag tag-err">${{esc(k)}}: ${{v}}</span>`).join("") || '<span class="pos">零错误标签命中</span>'}}</div>
              <table><thead><tr><th>ID</th><th>结果</th><th>命中错误标签</th><th>模型输出</th></tr></thead><tbody>${{rows}}</tbody></table>
            </div>
          `;
        }} catch (err) {{
          outEl.innerHTML = `<div class="card" style="border-color:var(--red);color:var(--red)">解析失败：${{esc(err.message)}}</div>`;
        }}
      }};
    }}

    function render() {{
      renderTabs();
      if (activeTab === "byo") {{
        renderByoPlayground();
        return;
      }}
      const suite = SUITES.find((s) => s.id === activeTab) || SUITES[0];
      if (!suite) return;
      if (suite.type === "judge") renderJudgeSuite(suite);
      else renderEvalSuite(suite);
    }}
    render();
  }})();
  </script>
</body>
</html>
"""


def build_site(
    examples_dir: str | Path,
    out_dir: str | Path,
    suite_order: tuple[str, ...] = ("monetization_governance", "doc_qa_grounding", "judge_calibration"),
) -> tuple[Path, list[dict[str, Any]]]:
    """Evaluate all suites under examples_dir and emit docs/index.html + docs/data/summary.json."""
    ex_root = Path(examples_dir)
    target = Path(out_dir)
    target.mkdir(parents=True, exist_ok=True)

    discovered = [p for p in ex_root.iterdir() if p.is_dir() and (p / "suite.json").is_file()]
    order_rank = {name: i for i, name in enumerate(suite_order)}
    discovered.sort(key=lambda p: (order_rank.get(p.name, 999), p.name))

    bundles = [build_suite_bundle(p) for p in discovered]
    html = render_html_workbench(bundles)
    index_path = target / "index.html"
    index_path.write_text(html, encoding="utf-8")

    data_dir = target / "data"
    data_dir.mkdir(parents=True, exist_ok=True)
    (data_dir / "summary.json").write_text(
        json.dumps({"suites": bundles}, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return index_path, bundles
