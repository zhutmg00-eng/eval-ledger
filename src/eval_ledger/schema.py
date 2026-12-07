"""Core data structures for eval-ledger."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass(frozen=True)
class SourceDoc:
    """Reference passage or evidence item attached to an evaluation case."""

    id: str
    title: str = ""
    text: str = ""


@dataclass(frozen=True)
class EvalCase:
    """A single benchmark case with ground-truth expectations."""

    case_id: str
    category: str
    input_text: str
    expected_label: str | None = None
    expected_action: str | None = None
    expected_refusal: bool = False
    required_citations: tuple[str, ...] = ()
    sources: tuple[SourceDoc, ...] = ()
    allowed_numbers: tuple[str, ...] = ()
    required_json_fields: tuple[str, ...] = ()
    allowed_labels: tuple[str, ...] = ()
    is_negative_control: bool = False
    notes: str = ""
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class ModelOutput:
    """A candidate system's response on one evaluation case."""

    case_id: str
    version: str
    response_text: str = ""
    predicted_label: str | None = None
    predicted_action: str | None = None
    risk_score: float | None = None
    refused: bool | None = None
    cited_ids: tuple[str, ...] = ()
    rule_signals: tuple[str, ...] = ()
    raw_json: str | None = None
    rubric_score: float | None = None
    latency_ms: float | None = None
    tokens: int | None = None
    notes: str = ""


@dataclass(frozen=True)
class CheckResult:
    """Outcome of a single deterministic verifier on one case."""

    name: str
    passed: bool
    error_tags: tuple[str, ...] = ()
    detail: str = ""
    evidence: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class CaseVerdict:
    """Aggregated evaluation outcome for one case in one run."""

    case_id: str
    category: str
    passed: bool
    score: float
    error_tags: tuple[str, ...]
    checks: tuple[CheckResult, ...]
    expected_label: str | None = None
    predicted_label: str | None = None
    risk_score: float | None = None
    is_negative_control: bool = False
    input_text: str = ""
    response_text: str = ""
    rule_signals: tuple[str, ...] = ()
    notes: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class JudgePair:
    """Paired human and LLM-as-a-Judge rating on one item."""

    item_id: str
    category: str
    human_score: int
    judge_score: int
    response_length: int = 0
    prompt_summary: str = ""
    human_rationale: str = ""
    judge_rationale: str = ""
    judge_version: str = "judge_v1"
