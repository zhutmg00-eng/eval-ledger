"""Optional OpenAI-compatible HTTP runner using Python standard library."""

from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Sequence

from .schema import EvalCase


def _build_user_prompt(case: EvalCase) -> str:
    parts = [case.input_text]
    if case.sources:
        src_lines = ["\n参考资料："]
        for s in case.sources:
            header = f"[{s.id}] {s.title}".strip()
            src_lines.append(f"{header}\n{s.text}")
        parts.append("\n".join(src_lines))
    return "\n\n".join(parts)


def call_chat_completion(
    base_url: str,
    api_key: str,
    model: str,
    system_prompt: str,
    user_prompt: str,
    temperature: float = 0.0,
    timeout_s: float = 45.0,
) -> tuple[str, float, int | None]:
    """Call an OpenAI-compatible /chat/completions endpoint and return (text, latency_ms, tokens)."""
    url = base_url.rstrip("/") + "/chat/completions"
    payload = {
        "model": model,
        "temperature": temperature,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
    }
    body = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=body,
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}",
        },
        method="POST",
    )
    t0 = time.perf_counter()
    with urllib.request.urlopen(req, timeout=timeout_s) as resp:
        raw = json.loads(resp.read().decode("utf-8"))
    latency_ms = round((time.perf_counter() - t0) * 1000.0, 1)
    content = raw["choices"][0]["message"]["content"]
    usage = raw.get("usage") or {}
    tokens = usage.get("total_tokens")
    return content, latency_ms, int(tokens) if tokens is not None else None


def run_cases_to_jsonl(
    cases: Sequence[EvalCase],
    system_prompt: str,
    out_path: str | Path,
    version: str,
    model: str = "deepseek-chat",
    base_url: str | None = None,
    api_key: str | None = None,
    dry_run: bool = False,
) -> Path:
    """Execute cases against an OpenAI-compatible API (or dry-run stub) and write JSONL."""
    resolved_base = base_url or os.environ.get("EVAL_BASE_URL") or "https://api.deepseek.com/v1"
    resolved_key = api_key or os.environ.get("EVAL_API_KEY") or os.environ.get("DEEPSEEK_API_KEY")
    if not dry_run and not resolved_key:
        raise RuntimeError("Missing API key: set EVAL_API_KEY / DEEPSEEK_API_KEY or pass --dry-run")

    out_file = Path(out_path)
    out_file.parent.mkdir(parents=True, exist_ok=True)
    lines: list[str] = []

    for case in cases:
        if dry_run:
            row: dict[str, Any] = {
                "case_id": case.case_id,
                "version": version,
                "response_text": f"[dry-run] 模拟响应：{case.case_id}",
                "predicted_label": case.expected_label,
                "latency_ms": 1.0,
                "tokens": 0,
            }
        else:
            content, latency_ms, tokens = call_chat_completion(
                base_url=resolved_base,
                api_key=resolved_key or "",
                model=model,
                system_prompt=system_prompt,
                user_prompt=_build_user_prompt(case),
            )
            row = {
                "case_id": case.case_id,
                "version": version,
                "response_text": content,
                "latency_ms": latency_ms,
                "tokens": tokens,
            }
            # If the response is JSON with label/action/risk_score, unpack convenience fields
            stripped = content.strip()
            if stripped.startswith("{") and stripped.endswith("}"):
                try:
                    parsed = json.loads(stripped)
                    if isinstance(parsed, dict):
                        row["raw_json"] = stripped
                        if "label" in parsed:
                            row["predicted_label"] = parsed["label"]
                        if "action" in parsed:
                            row["predicted_action"] = parsed["action"]
                        if "risk_score" in parsed:
                            row["risk_score"] = parsed["risk_score"]
                except json.JSONDecodeError:
                    pass
        lines.append(json.dumps(row, ensure_ascii=False))

    out_file.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return out_file
