"""Portable contracts shared by the factory, CLI and HTTP application."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

ToolName = Literal["csv_lookup", "calculator", "current_date", "weather"]
CaseKind = Literal["answerable", "refusal", "ambiguous", "cross_document"]
Failure = Literal["retrieval_miss", "prompt_defect", "hallucination", "wrong_refusal"]


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Source(StrictModel):
    id: str
    name: str
    locator: str
    text: str


class Chunking(StrictModel):
    size_words: int = Field(120, ge=40, le=300)
    overlap_words: int = Field(24, ge=0, le=39)


class Retrieval(StrictModel):
    top_k: int = Field(3, ge=1, le=12)
    per_source_limit: int = Field(2, ge=1, le=12)
    diversify: bool = False
    decompose: bool = False


class Topic(StrictModel):
    name: str
    evidence: list[Source] = Field(default_factory=list)


class Requirements(StrictModel):
    brief: str
    scope: str
    audience: str
    tone: str
    must_answer: list[Topic]
    must_refuse: list[str]
    gaps: list[str]
    questions: list[str] = Field(default_factory=list, max_length=5)
    answers: list[str] = Field(default_factory=list, max_length=5)
    requested_tools: list[ToolName] = Field(default_factory=list)
    corpus_digest: str
    status: Literal["ready", "limited", "blocked"]
    notes: list[str] = Field(default_factory=list)


class OutputContract(StrictModel):
    statuses: list[Literal["answer", "refusal", "clarify"]] = Field(
        default_factory=lambda: ["answer", "refusal", "clarify"]
    )
    citation_fields: list[str] = Field(default_factory=lambda: ["source_id", "quote"])
    document_answers: Literal["verified_extracts"] = "verified_extracts"
    max_citations: int = Field(4, ge=1, le=8)


class Definition(StrictModel):
    schema_version: Literal[1] = 1
    name: str
    system_prompt: str
    chunking: Chunking = Field(default_factory=Chunking)
    retrieval: Retrieval = Field(default_factory=Retrieval)
    tools: list[ToolName] = Field(default_factory=list)
    output_contract: OutputContract = Field(default_factory=OutputContract)
    requirements: Requirements
    model: str
    provider: Literal["ollama", "groq"] = "ollama"


class Quote(StrictModel):
    source_id: str
    quote: str


class AgentDecision(StrictModel):
    passage_ids: list[str] = Field(max_length=8)


class Citation(Quote):
    document: str
    locator: str


class Reply(StrictModel):
    status: Literal["answer", "refusal", "clarify"]
    answer: str
    citations: list[Citation] = Field(default_factory=list)
    tool: ToolName | None = None
    retrieved: list[Source] = Field(default_factory=list)
    attempted: list[Quote] = Field(default_factory=list)
    validity_error: str | None = None


class Fact(StrictModel):
    document: str
    locator: str
    quote: str


class Case(StrictModel):
    id: str
    kind: CaseKind
    question: str
    expected: Literal["answer", "refusal", "clarify"]
    facts: list[Fact] = Field(default_factory=list)
    split: Literal["repair", "holdout"] = "repair"
    generated_by: str


class Result(StrictModel):
    case: Case
    reply: Reply
    grounded: bool
    correct: bool
    refusal_ok: bool
    passed: bool
    failure: Failure | None
    reason: str


class Score(StrictModel):
    iteration: int
    split: Literal["repair", "holdout", "regression"]
    passed: int
    total: int
    by_kind: dict[str, dict[str, int]]
    failures: dict[str, int]


class Change(StrictModel):
    iteration: int
    changes: list[str]
    why: str
    case_ids: list[str]
    before: int
    after: int | None
    total: int
    accepted: bool


class Report(StrictModel):
    model: str
    provider: Literal["ollama", "groq"] = "ollama"
    status: Literal["passed", "limited", "blocked", "budget", "failed"]
    stop_reason: str
    scorecards: list[Score]
    selected_iteration: int
    remaining: list[dict[str, str]]
    notes: list[str]
    budget: dict[str, int | float]
