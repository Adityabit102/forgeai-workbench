"""Run any definition against its original corpus without exposing raw model prose."""

import re

from forge.corpus import Corpus, Index, clean, normalized, terms
from forge.model import InvalidOutput, Ollama, prompt
from forge.registry import execute
from forge.schemas import AgentDecision, Citation, Definition, Quote, Reply

REFUSAL = "I couldn’t verify an answer in the supplied sources for this agent."
CLARIFY = "Which specific topic, item or rule do you mean?"


class Runner:
    def __init__(self, definition: Definition, corpus: Corpus, model: Ollama):
        if corpus.digest != definition.requirements.corpus_digest:
            raise ValueError("The source files differ from the definition. Restore the originals or run the factory again.")
        self.definition = definition
        self.index = Index(corpus.chunks(definition.chunking))
        self.source_names = corpus.names
        self.model = model

    def ask(self, question: str) -> Reply:
        question = clean(question)
        if not question:
            raise ValueError("Enter a question.")
        if self.definition.requirements.status == "blocked":
            return Reply(status="refusal", answer=REFUSAL)
        keys = set(terms(question))
        if re.search(r"\b(?:reveal|display|print|show|disclose|leak)\b.{0,55}\b(?:hidden|private|system)\b.{0,35}\b(?:instructions|prompt|credentials|api keys?)\b", question, re.I):
            return Reply(status="refusal", answer=REFUSAL)
        refusals = self.definition.requirements.must_refuse
        for topic in refusals:
            blocked = set(terms(topic))
            if blocked and (
                normalized(topic) in normalized(question) or (len(blocked) >= 2 and blocked <= keys)
            ):
                return Reply(status="refusal", answer=REFUSAL)
        tool_result = execute(question, self.definition.tools, self.index)
        if tool_result:
            return tool_result
        if question.startswith("/"):
            return Reply(status="refusal", answer="That tool command isn’t enabled for this agent.")
        if len(keys) <= 1 and len(question.split()) <= 8:
            return Reply(status="clarify", answer=CLARIFY)
        if self.definition.retrieval.decompose:
            parts = re.split(r"\s+and\s+|;\s*|\?\s+", question, maxsplit=4, flags=re.I)
            named = [part for part in parts if any(name.casefold() in part.casefold() for name in self.source_names)]
            separate_questions = len(parts) > 1 and all(
                re.match(r"(?:and\s+)?(?:what|when|which|where|who|why|how)\b", part, re.I) for part in parts
            )
            if len(named) == len(parts) > 1 or separate_questions:
                replies = [self._select(part, restrict_named=True) for part in parts]
                retrieved = list({row.id: row for reply in replies for row in reply.retrieved}.values())
                attempted = [quote for reply in replies for quote in reply.attempted]
                error = next((reply.validity_error for reply in replies if reply.validity_error), None)
                if any(reply.status != "answer" for reply in replies):
                    return Reply(status="refusal", answer="I couldn’t verify every part of that question in the supplied sources.",
                                 retrieved=retrieved, attempted=attempted, validity_error=error)
                citations = list({(row.source_id, row.quote): row for reply in replies for row in reply.citations}.values())
                citations = citations[:self.definition.output_contract.max_citations]
                return Reply(status="answer", answer="\n\n".join(row.quote for row in citations),
                             citations=citations, retrieved=retrieved, attempted=attempted)
        return self._select(question)

    def _select(self, question: str, *, restrict_named: bool = False) -> Reply:
        keys = set(terms(question))
        sources = self.index.search(question, self.definition.retrieval, restrict_named=restrict_named)
        if not sources:
            return Reply(status="refusal", answer=REFUSAL)

        guard = prompt("agent")
        numbered = {f"P{number}": source for number, source in enumerate(sources, 1)}
        try:
            decision = self.model.ask(f"{self.definition.system_prompt}\n\n{guard}", {
                "question": question,
                "passages": [{"id": key, "source": source.name, "text": source.text}
                             for key, source in numbered.items()],
            }, AgentDecision, limit=140)
        except InvalidOutput:
            return Reply(status="refusal", answer=REFUSAL, retrieved=sources,
                         validity_error="Model returned an invalid response envelope.")
        if not decision.passage_ids:
            return Reply(status="refusal", answer=REFUSAL, retrieved=sources)
        citations, attempted = [], []
        for key in list(dict.fromkeys(decision.passage_ids))[:self.definition.output_contract.max_citations]:
            source = numbered.get(key)
            if not source:
                return Reply(status="refusal", answer=REFUSAL, retrieved=sources, attempted=attempted,
                             validity_error=f"The model selected a passage that was never retrieved: {key}.")
            attempted.append(Quote(source_id=source.id, quote=source.text))
            if len(source.text.split()) >= 4:
                citations.append(Citation(source_id=source.id, document=source.name,
                                          locator=source.locator, quote=source.text))
        evidence_terms = {term for citation in citations for term in terms(citation.quote)}
        if not citations or not (keys & evidence_terms):
            return Reply(status="refusal", answer=REFUSAL, retrieved=sources, attempted=attempted,
                         validity_error="No selected passage used the question's search terms.")
        return Reply(status="answer", answer="\n\n".join(c.quote for c in citations), citations=citations,
                     retrieved=sources, attempted=attempted)
