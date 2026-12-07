# eval-ledger

轻量级大模型评测与 Badcase 迭代账本（Python 标准库实现，零第三方运行依赖）。用于做确定性防幻觉核验、版本配对回归对比、治理阈值仿真以及人机一致性审计，并生成可离线打开的单文件交互 HTML 报告。

项目从个人日常做 AI 评测与策略排查的需求出发，借助 AI 编程工具（Vibe Coding）辅助完成。

- **在线交互报告（GitHub Pages）**：[https://zhutmg00-eng.github.io/eval-ledger/](https://zhutmg00-eng.github.io/eval-ledger/)（若当前网络无法直连 `*.github.io`，可直接下载仓库中的 `docs/index.html` 本地离线双击打开，效果完全一致）
- **设计思路与指标取舍**：[docs/design_notes.md](docs/design_notes.md)

## 界面预览

![治理策略迭代与阈值仿真](docs/screenshots/governance_workbench.png)

![人机一致性与长度偏好审计](docs/screenshots/judge_calibration.png)

## 解决什么问题

做 Prompt / Agent 策略迭代时，常见四个痛点：
1. 只看平均分，看不出新版到底**修了哪些、又把哪些原本对的样本改坏了（回退）**；
2. 错例散落在表格里，缺少统一的 **Badcase 错误标签**（漏判、误报、虚构引用、编造数字、格式损坏等）来排优先级；
3. 治理类场景需要权衡**精确率与召回率**，调阈值前后缺少直观对照；
4. 引入 **LLM-as-a-Judge** 替代人工打分时，难以量化裁判是否存在偏宽松或偏爱长回复的问题。

## 核心能力

- **确定性核验器（`checkers.py`）**：来源编号锚定检查（`unsupported_citation` / `missing_citation`）、数值一致性检查（`hallucinated_number`）、JSON 结构与枚举检查（`format_error`）、超范围拒答检查（`missed_refusal` / `over_refusal`）及治理标签/处置动作核对（`false_positive` / `missed_violation`）。
- **配对回归与统计检验（`diff.py`）**：按 `case_id` 拆分 Fixed / Regressed / Still Pass / Still Fail，计算错误标签变化、Exact McNemar 检验 p 值与固定种子 Bootstrap 95% 置信区间。
- **治理阈值仿真（`metrics.py`）**：基于模型输出的风险分，扫描 `0.10–0.90` 阈值区间下的 Precision / Recall / F1 / FPR 变化。
- **人机一致性审计（`agreement.py`）**：计算无权与二次加权 Cohen's Kappa（内置零变异退化告警）、±1 分一致率、MAE、Spearman 秩相关、平均偏差（Judge - Human）及回复长度偏好相关，并按分差倒序输出分歧样本切片。
- **单文件离线 HTML 报告（`report.py`）**：零外部 CDN 依赖，内嵌版本对比、阈值滑块、混淆矩阵、逐例明细展开与浏览器端本地 JSONL 离线核验页。

## 内置演示套件（构造基准）

> 说明：以下 3 套数据均为流程演示构造的合成样例（非真实平台线上数据），用于完整展示评测、回退拦截与裁判校准链路；表内全部数字均由 `eval-ledger` 直接从 `examples/` 算得，并由自动化测试核验一致。

### 1. 创作者变现治理识别（`examples/monetization_governance`，36 例）

| 版本 | 总体通过率 | Precision | Recall | F1 | FPR（误报率） | 相对上一版变化 |
| :--- | :---: | :---: | :---: | :---: | :---: | :--- |
| `v1_prompt_only` | 50.0% (18/36) | 76.2% | 61.5% | 68.1% | 50.0% | 基线 |
| `v2_rule_plus_llm` | 86.1% (31/36) | 86.2% | 96.2% | 90.9% | 40.0% | 修复 15 / **回退 2**（`MG-32`、`MG-33`），McNemar `p=0.00235` |
| `v3_calibrated_exemptions` | 94.4% (34/36) | 96.2% | 96.2% | 96.2% | 10.0% | 修复 3 / 回退 0，McNemar `p=0.25` |

### 2. 文档问答与证据溯源（`examples/doc_qa_grounding`，24 例）

| 版本 | 总体通过率 | 引用锚定率 | 数字一致率 | 拒答准确率 | 说明 |
| :--- | :---: | :---: | :---: | :---: | :--- |
| `v1_naive_rag` | 37.5% (9/24) | 75.0% | 66.7% | 75.0% | 8 处数字幻觉、5 处应拒未拒、2 处虚构引用编号 |
| `v2_grounded_prompt` | 95.8% (23/24) | 100.0% | 100.0% | 95.8% | 修复 14 / 回退 0，McNemar `p=0.000122` |

### 3. 人机一致性与裁判校准（`examples/judge_calibration`，30 例 · 1–5 分制）

| 裁判版本 | 精确一致 | ±1 分一致 | 加权 Kappa | 平均偏差 (J-H) | 长度偏好 ρ | 诊断结论 |
| :--- | :---: | :---: | :---: | :---: | :---: | :--- |
| `judge_v1_loose` | 36.7% | 70.0% | 0.418 | +0.667 | +0.949 | 触发告警：明显偏宽松且偏好长回复 |
| `judge_v2_anchored` | 93.3% | 100.0% | 0.978 | +0.067 | +0.278 | 加入分档扣分锚点后偏差与长度偏好收敛 |

## 快速开始

环境要求：Python 3.10+（无需额外安装第三方依赖）。

```bash
# 本地可编辑安装（或直接用 PYTHONPATH=src python -m eval_ledger）
pip install -e .

# 1. 评分单次运行
eval-ledger score \
  --cases examples/monetization_governance/cases.jsonl \
  --outputs examples/monetization_governance/runs/v3_calibrated_exemptions.jsonl

# 2. 版本配对回归对比（支持 md / json / html）
eval-ledger diff \
  --cases examples/monetization_governance/cases.jsonl \
  --base examples/monetization_governance/runs/v1_prompt_only.jsonl \
  --cand examples/monetization_governance/runs/v2_rule_plus_llm.jsonl \
  --format html --out out/diff_v1_v2.html

# 3. 审计人机一致性与长度偏好
eval-ledger audit-judge \
  --annotations examples/judge_calibration/judge_v1_loose.jsonl

# 4. 重新构建交互式展示页（输出到 docs/index.html）
eval-ledger build-site --examples-dir examples --out-dir docs

# 5. 运行自动化测试
PYTHONPATH=src python -m unittest discover -s tests -v
```

如需对真实 OpenAI 兼容接口（如 DeepSeek）跑评测集，可使用内置 `run` 子命令（支持 `--dry-run` 离线演练）：

```bash
eval-ledger run --cases examples/doc_qa_grounding/cases.jsonl --prompt "只依据参考资料作答并标注来源编号" --out out/dry.jsonl --dry-run
```

## 目录结构

- `src/eval_ledger/`：核心引擎（`schema.py`、`checkers.py`、`metrics.py`、`diff.py`、`agreement.py`、`runner.py`、`report.py`、`cli.py`）
- `examples/`：3 套完整演示基准与各版本输出 JSONL
- `docs/`：自动生成的离线交互页面（`index.html`、`data/summary.json`）与设计笔记（`design_notes.md`）
- `scripts/generate_demo_suites.py`：演示集可复现生成脚本
- `tests/`：核心逻辑、统计检验、CLI 与产物一致性自动化测试
