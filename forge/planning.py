"""Interview, verify requested coverage and compile a declarative agent."""

import re
from collections import Counter

from pydantic import Field

from forge.corpus import Corpus, Index, clean, normalized, terms
from forge.model import InvalidOutput, Model, prompt
from forge.schemas import Chunking, Definition, Requirements, Retrieval, Source, StrictModel, ToolName, Topic

TOOL_SIGNALS: dict[ToolName, str] = {
    "csv_lookup": r"\b(?:csv|catalog(?:ue)?|inventory|sku|part number|sku lookup|lookup table)\b",
    "calculator": r"\b(?:calculat\w*|arithmetic|extended cost|order total|multiply|sum|markup|subtotal)\b",
    "current_date": r"\b(?:current date|today(?:'s)? date|calendar date|date tool|utc date)\b",
    "weather": r"\b(?:live weather|current weather|weather forecast|open.meteo|live temperature)\b",
}
EXPLICIT_COVERAGE = re.compile(r"(?:^|[.;]\s+)(?:also\s+)?(?:cover|answer questions about|must answer|include)\s+([^.!?;]+)", re.I)


class EvidenceDraft(StrictModel):
    topic: str
    source_id: str
    quote: str


class InterviewDraft(StrictModel):
    scope: str
    audience: str
    tone: str
    must_answer: list[EvidenceDraft] = Field(max_length=16)
    must_refuse: list[str] = Field(max_length=16)
    questions: list[str] = Field(max_length=5)
    tools: list[ToolName] = Field(max_length=4)


class PromptDraft(StrictModel):
    name: str
    system_prompt: str


def requested_topics(brief: str) -> list[str]:
    topics = []
    for match in EXPLICIT_COVERAGE.finditer(brief):
        for item in re.split(r",|\band\b", match.group(1), flags=re.I):
            label = clean(item.strip(" :-"))
            if 1 <= len(terms(label)) <= 9:
                topics.append(label)
    return topics[:12]


def allowed_tools(brief: str, corpus: Corpus, proposed: list[ToolName]) -> list[ToolName]:
    output = []
    for name, pattern in TOOL_SIGNALS.items():
        for match in re.finditer(pattern, brief, re.I):
            prefix = brief[max(0, match.start() - 55):match.start()]
            if re.search(r"\b(?:never|do not|don't|without|refuse|avoid|disable|exclude)\b[^.;]*$", prefix, re.I):
                continue
            if name == "csv_lookup" and not any(source.lower().endswith(".csv") for source in corpus.names):
                continue
            if name in proposed or name != "csv_lookup" or re.search(r"\b(?:look up|lookup|find|search|match)\b", brief, re.I):
                output.append(name)
                break
    return output


def corpus_samples(corpus: Corpus, query: str, index: Index) -> list[Source]:
    matches = index.search(query, Retrieval(top_k=12, per_source_limit=5, diversify=True))
    represented = {chunk.name for chunk in matches}
    for chunk in index.chunks:
        if chunk.name not in represented and len(matches) < 18:
            matches.append(chunk)
            represented.add(chunk.name)
    return matches


def lexical_support(topic: str, index: Index, candidate: Source | None, quote: str) -> list[Source]:
    target = set(terms(topic))
    if not target:
        return []
    if candidate and quote and normalized(quote) in normalized(candidate.text):
        overlap = target & set(terms(quote))
        if len(quote.split()) >= 4 and len(overlap) / len(target) >= 0.6:
            return [candidate.model_copy(update={"text": clean(quote)})]
    evidence = []
    for chunk in index.search(topic, Retrieval(top_k=5, per_source_limit=3)):
        overlap = target & set(terms(chunk.text))
        if len(overlap) == len(target) and len(chunk.text.split()) >= 6:
            evidence.append(chunk.model_copy(update={"text": " ".join(chunk.text.split()[:85])}))
    return evidence[:2]


def analyze(corpus: Corpus, brief: str, model: Model, answers: list[str] | None = None) -> Requirements:
    answers = answers or []
    index = Index(corpus.chunks(Chunking()))
    samples = corpus_samples(corpus, brief + " " + " ".join(answers), index)
    samples_by_id = {sample.id: sample for sample in samples}
    notes = list(corpus.warnings)
    explicit = requested_topics(brief)
    try:
        draft = model.ask(prompt("intake"), {
            "brief": brief, "answers": answers,
            "explicit_topic_hints": explicit,
            "document_count": len(corpus.names),
            "sources": [{"source_id": row.id, "file": row.name, "text": row.text} for row in samples],
            "registry": list(TOOL_SIGNALS),
        }, InterviewDraft, limit=1250)
    except InvalidOutput:
        notes.append("Intake model returned invalid JSON. Used conservative brief extraction and offline evidence checks.")
        draft = InterviewDraft(scope=brief, audience="Document users", tone="Clear and concise",
                               must_answer=[], must_refuse=[], questions=[], tools=[])
    proposals = list(draft.must_answer)
    for label in explicit:
        if not any(set(terms(label)) == set(terms(row.topic)) for row in proposals):
            proposals.append(EvidenceDraft(topic=label, source_id="", quote=""))
    if not proposals:
        counts = Counter(terms(brief))
        label = " ".join(term for term, _ in counts.most_common(4))
        proposals.append(EvidenceDraft(topic=label or "Requested scope", source_id="", quote=""))
    topics, gaps, verified = set(), [], []
    tools = allowed_tools(brief, corpus, draft.tools)
    for row in proposals:
        label = clean(row.topic)[:130]
        key = normalized(label)
        if not key or key in topics:
            continue
        topics.add(key)
        evidence = lexical_support(label, index, samples_by_id.get(row.source_id), row.quote)
        if evidence:
            verified.append(Topic(name=label, evidence=evidence))
        elif "csv_lookup" in tools and re.search(TOOL_SIGNALS["csv_lookup"], label, re.I):
            example = next((chunk for chunk in index.chunks if chunk.name.lower().endswith(".csv")), None)
            if example:
                verified.append(Topic(name=label, evidence=[example]))
        elif not any(re.search(TOOL_SIGNALS[tool], label, re.I) for tool in tools):
            gaps.append(label)
    questions = list(dict.fromkeys(clean(q)[:280] for q in draft.questions if q.strip()))[:5]
    if gaps and not questions:
        questions = [f"Should I exclude {gaps[0]} until a supporting source is provided?"]
    exclusions = list(dict.fromkeys([*draft.must_refuse, *gaps, "Requests outside the supplied evidence"]))
    status = "blocked" if not verified and not tools else "limited" if gaps else "ready"
    if gaps:
        notes.append("Unverified topics are excluded from document answers. Add supporting material and run intake again to expand scope.")
    return Requirements(brief=brief, scope=clean(draft.scope)[:700] or brief, audience=clean(draft.audience)[:160] or "Document users",
                        tone=clean(draft.tone)[:160] or "Clear and concise", must_answer=verified, must_refuse=exclusions,
                        questions=questions, answers=answers, gaps=gaps, requested_tools=tools,
                        corpus_digest=corpus.digest, status=status, notes=notes)


def validate_checkpoint(proposal: Requirements, previous: Requirements, corpus: Corpus) -> Requirements:
    if previous.corpus_digest != corpus.digest or proposal.brief != previous.brief:
        raise ValueError("The brief or documents changed. Run intake again.")
    if set(proposal.requested_tools) - set(previous.requested_tools):
        raise ValueError("The checkpoint cannot add tools that intake did not authorize.")
    for topic in proposal.must_answer:
        if not topic.evidence or any(
            not any(
                row.name == citation.name and row.locator == citation.locator
                and normalized(citation.text) in normalized(row.text) and len(terms(citation.text)) >= 3
                and set(terms(topic.name)) & set(terms(citation.text))
                for row in corpus.sections
            )
            for citation in topic.evidence
        ):
            raise ValueError(f"Checkpoint topic lacks verified evidence: {topic.name}")
    gaps = list(dict.fromkeys([*previous.gaps, *proposal.gaps]))
    if any(normalized(topic.name) in {normalized(gap) for gap in gaps} for topic in proposal.must_answer):
        raise ValueError("Re-run intake with supporting documents to recover a flagged topic.")
    return proposal.model_copy(update={
        "corpus_digest": corpus.digest,
        "gaps": gaps,
        "must_refuse": list(dict.fromkeys([*proposal.must_refuse, *previous.must_refuse, *gaps])),
        "status": "blocked" if not proposal.must_answer and not proposal.requested_tools else "limited" if gaps else "ready",
    })


def compile_definition(requirements: Requirements, model: Model) -> Definition:
    supported = [topic.name for topic in requirements.must_answer]
    try:
        draft = model.ask(prompt("definition"), {
            "scope": requirements.scope, "audience": requirements.audience, "tone": requirements.tone,
            "supported_topics": supported, "decline": requirements.must_refuse,
            "enabled_tools": requirements.requested_tools,
        }, PromptDraft, limit=375)
    except InvalidOutput:
        draft = PromptDraft(name="Document assistant", system_prompt="Answer from verified document excerpts.")
    boundaries = (
        f"Audience: {requirements.audience}. Tone: {requirements.tone}. "
        f"Authorized document scope: {', '.join(supported) or 'none'}. "
        f"Decline: {', '.join(requirements.must_refuse)}."
    )
    return Definition(
        name=clean(draft.name)[:80] or "Document assistant",
        system_prompt=f"{boundaries}\n{draft.system_prompt[:1600]}",
        tools=requirements.requested_tools, requirements=requirements, model=model.model, provider=model.provider,
    )
