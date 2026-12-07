"""JSONL and CSV loaders/writers with strict UTF-8 and line-level error reporting."""

from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any

from .schema import EvalCase, JudgePair, ModelOutput, SourceDoc


def _as_tuple_str(val: Any) -> tuple[str, ...]:
    if not val:
        return ()
    if isinstance(val, str):
        parts = [p.strip() for p in val.split(",") if p.strip()]
        return tuple(parts)
    if isinstance(val, (list, tuple)):
        return tuple(str(x).strip() for x in val if str(x).strip())
    return (str(val).strip(),)


def _parse_bool(val: Any) -> bool:
    if isinstance(val, bool):
        return val
    if val is None:
        return False
    return str(val).strip().lower() in {"1", "true", "yes", "y"}


def _parse_opt_bool(val: Any) -> bool | None:
    if val is None or val == "":
        return None
    return _parse_bool(val)


def _parse_opt_float(val: Any) -> float | None:
    if val is None or val == "":
        return None
    return float(val)


def _parse_opt_int(val: Any) -> int | None:
    if val is None or val == "":
        return None
    return int(float(val))


def load_records(path: str | Path) -> list[dict[str, Any]]:
    """Load JSONL, JSON array, or CSV file into a list of dicts."""
    p = Path(path)
    if not p.exists():
        raise FileNotFoundError(f"Input file not found: {p}")
    suffix = p.suffix.lower()
    text = p.read_text(encoding="utf-8-sig")
    if suffix == ".csv":
        reader = csv.DictReader(text.splitlines())
        return [dict(row) for row in reader if any((v or "").strip() for v in row.values())]
    if suffix == ".json":
        data = json.loads(text)
        if not isinstance(data, list):
            raise ValueError(f"Expected JSON array in {p}, got {type(data).__name__}")
        return data
    records: list[dict[str, Any]] = []
    for lineno, raw in enumerate(text.splitlines(), 1):
        line = raw.strip()
        if not line:
            continue
        try:
            obj = json.loads(line)
        except json.JSONDecodeError as exc:
            raise ValueError(f"{p}:{lineno}: invalid JSON ({exc})") from exc
        if not isinstance(obj, dict):
            raise ValueError(f"{p}:{lineno}: expected JSON object")
        records.append(obj)
    return records


def load_cases(path: str | Path) -> list[EvalCase]:
    """Load benchmark cases from JSONL/JSON/CSV."""
    records = load_records(path)
    cases: list[EvalCase] = []
    seen: set[str] = set()
    for idx, row in enumerate(records, 1):
        cid = str(row.get("case_id") or "").strip()
        if not cid:
            raise ValueError(f"{path} row {idx}: missing 'case_id'")
        if cid in seen:
            raise ValueError(f"{path} row {idx}: duplicate case_id '{cid}'")
        seen.add(cid)

        raw_sources = row.get("sources") or []
        if isinstance(raw_sources, str):
            raw_sources = json.loads(raw_sources) if raw_sources.strip() else []
        sources = tuple(
            SourceDoc(
                id=str(s.get("id", "")).strip(),
                title=str(s.get("title", "")).strip(),
                text=str(s.get("text", "")),
            )
            for s in raw_sources
            if isinstance(s, dict) and s.get("id")
        )

        cases.append(
            EvalCase(
                case_id=cid,
                category=str(row.get("category") or "general").strip(),
                input_text=str(row.get("input_text") or row.get("input") or ""),
                expected_label=(
                    str(row["expected_label"]).strip()
                    if row.get("expected_label") not in (None, "")
                    else None
                ),
                expected_action=(
                    str(row["expected_action"]).strip()
                    if row.get("expected_action") not in (None, "")
                    else None
                ),
                expected_refusal=_parse_bool(row.get("expected_refusal")),
                required_citations=_as_tuple_str(row.get("required_citations")),
                sources=sources,
                allowed_numbers=_as_tuple_str(row.get("allowed_numbers")),
                required_json_fields=_as_tuple_str(row.get("required_json_fields")),
                allowed_labels=_as_tuple_str(row.get("allowed_labels")),
                is_negative_control=_parse_bool(row.get("is_negative_control")),
                notes=str(row.get("notes") or ""),
                metadata=row.get("metadata") if isinstance(row.get("metadata"), dict) else {},
            )
        )
    return cases


def load_outputs(path: str | Path, default_version: str | None = None) -> list[ModelOutput]:
    """Load model outputs for one run from JSONL/JSON/CSV."""
    p = Path(path)
    records = load_records(p)
    fallback_ver = default_version or p.stem
    outputs: list[ModelOutput] = []
    seen: set[str] = set()
    for idx, row in enumerate(records, 1):
        cid = str(row.get("case_id") or "").strip()
        if not cid:
            raise ValueError(f"{p} row {idx}: missing 'case_id'")
        if cid in seen:
            raise ValueError(f"{p} row {idx}: duplicate case_id '{cid}'")
        seen.add(cid)

        outputs.append(
            ModelOutput(
                case_id=cid,
                version=str(row.get("version") or fallback_ver).strip(),
                response_text=str(row.get("response_text") or row.get("output") or ""),
                predicted_label=(
                    str(row["predicted_label"]).strip()
                    if row.get("predicted_label") not in (None, "")
                    else None
                ),
                predicted_action=(
                    str(row["predicted_action"]).strip()
                    if row.get("predicted_action") not in (None, "")
                    else None
                ),
                risk_score=_parse_opt_float(row.get("risk_score")),
                refused=_parse_opt_bool(row.get("refused")),
                cited_ids=_as_tuple_str(row.get("cited_ids")),
                rule_signals=_as_tuple_str(row.get("rule_signals")),
                raw_json=str(row["raw_json"]) if row.get("raw_json") not in (None, "") else None,
                rubric_score=_parse_opt_float(row.get("rubric_score")),
                latency_ms=_parse_opt_float(row.get("latency_ms")),
                tokens=_parse_opt_int(row.get("tokens")),
                notes=str(row.get("notes") or ""),
            )
        )
    return outputs


def load_judge_pairs(path: str | Path) -> list[JudgePair]:
    """Load paired human vs. LLM-as-a-Judge annotations."""
    p = Path(path)
    records = load_records(p)
    pairs: list[JudgePair] = []
    for idx, row in enumerate(records, 1):
        iid = str(row.get("item_id") or row.get("case_id") or "").strip()
        if not iid:
            raise ValueError(f"{p} row {idx}: missing 'item_id'")
        pairs.append(
            JudgePair(
                item_id=iid,
                category=str(row.get("category") or "general").strip(),
                human_score=int(row["human_score"]),
                judge_score=int(row["judge_score"]),
                response_length=int(row.get("response_length") or 0),
                prompt_summary=str(row.get("prompt_summary") or ""),
                human_rationale=str(row.get("human_rationale") or ""),
                judge_rationale=str(row.get("judge_rationale") or ""),
                judge_version=str(row.get("judge_version") or p.stem).strip(),
            )
        )
    return pairs


def save_json(path: str | Path, payload: Any) -> Path:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return p
