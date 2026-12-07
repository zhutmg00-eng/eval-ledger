# 示例评测集与数据格式说明

`examples/` 下包含 3 套构造演示基准（均用于展示评测链路，不代表真实平台线上数据）：

- `monetization_governance/`：36 例创作者变现治理识别样本，含 `v1_prompt_only`、`v2_rule_plus_llm`、`v3_calibrated_exemptions` 三轮输出。
- `doc_qa_grounding/`：24 例文档问答与证据溯源样本（含 6 例超范围拒答对照），含 `v1_naive_rag` 与 `v2_grounded_prompt` 两轮输出。
- `judge_calibration/`：30 组 1–5 分制人工与大模型裁判配对评分，含 `judge_v1_loose` 与 `judge_v2_anchored` 两版裁判。

## JSONL 字段说明

### 1. 评测集 `cases.jsonl`

每行一个 JSON 对象，必填字段为 `case_id`、`category`、`input_text`；按需配置校验字段：

- 治理/分类场景：`expected_label`、`expected_action`、`required_json_fields`、`allowed_labels`、`is_negative_control`
- 文档问答/防幻觉场景：`sources`（`[{"id": "S1", "title": "...", "text": "..."}]`）、`required_citations`、`expected_refusal`、`allowed_numbers`

### 2. 模型输出 `runs/*.jsonl`

每行一个 JSON 对象，按 `case_id` 与评测集配对：

- 通用：`case_id`、`version`、`response_text`、`latency_ms`、`tokens`、`notes`
- 治理/分类：`predicted_label`、`predicted_action`、`risk_score`（0–1，用于阈值仿真）、`raw_json`、`rule_signals`

### 3. 人机一致性 `judge_*.jsonl`

每行一个 JSON 对象：

- `item_id`、`category`、`human_score`（1–5）、`judge_score`（1–5）、`response_length`、`prompt_summary`、`human_rationale`、`judge_rationale`、`judge_version`

如需重新生成全部演示数据，运行：

```bash
python scripts/generate_demo_suites.py
```
