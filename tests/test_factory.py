from pathlib import Path

import pytest

from forge.corpus import Chunking, Index, read_corpus
from forge.evaluation import generate, judge
from forge.factory import build
from forge.model import Budget, InvalidOutput
from forge.planning import EvidenceDraft, InterviewDraft, PromptDraft, analyze, validate_checkpoint
from forge.registry import arithmetic, execute
from forge.runner import Runner
from forge.schemas import AgentDecision, Case, Definition, Fact

ROOT = Path(__file__).resolve().parents[1]


class Stub:
    model = "test-double"
    provider = "ollama"

    def __init__(self):
        self.budget = Budget()

    def ask(self, system, data, schema, limit=500):
        if schema is InterviewDraft:
            source = next(row for row in data["sources"] if "service inspections" in row["text"].lower())
            return schema(scope="Service inspection rules", audience="Field staff", tone="Plain",
                          must_answer=[EvidenceDraft(topic="service inspections", source_id=source["source_id"],
                                                     quote="Service inspections require two signed copies.")],
                          must_refuse=[], questions=[], tools=[])
        if schema is PromptDraft:
            return schema(name="Inspection assistant", system_prompt="Use the supplied rules.")
        if schema is AgentDecision:
            row = data["passages"][0]
            return schema(passage_ids=[row["id"]])
        raise InvalidOutput("test fallback")


@pytest.fixture
def material(tmp_path):
    docs = tmp_path / "documents"
    docs.mkdir()
    (docs / "inspections.md").write_text("# Inspections\n\nService inspections require two signed copies.\n\n"
                                         "Service inspections begin at the north entrance at 08:30.")
    (docs / "dispatch.txt").write_text("Dispatch acknowledgments must reach the team by 17:30 each Friday.")
    return docs


def test_groundability_and_checkpoint(material):
    corpus = read_corpus(material)
    brief = "Assistant for the field team. Cover service inspections and weekend merger phone lists."
    result = analyze(corpus, brief, Stub())
    assert result.status == "limited"
    assert "weekend merger phone lists" in result.gaps
    assert result.must_answer[0].evidence[0].name == "inspections.md"
    assert len(result.questions) <= 5
    edited = result.model_copy(update={"tone": "Warm and direct"})
    assert validate_checkpoint(edited, result, corpus).tone == "Warm and direct"
    with pytest.raises(ValueError, match="cannot add tools"):
        validate_checkpoint(edited.model_copy(update={"requested_tools": ["weather"]}), result, corpus)


def test_eval_case_generation_is_derived_and_distinct(material):
    corpus = read_corpus(material)
    req = analyze(corpus, "Field assistant. Cover service inspections and dispatch acknowledgments.", Stub())
    cases, _ = generate(corpus, req, Stub())
    assert len(cases) >= 20
    assert len(cases) == len({case.question for case in cases})
    assert {"answerable", "cross_document", "refusal", "ambiguous"} <= {case.kind for case in cases}
    assert {case.split for case in cases} == {"repair", "holdout"}
    for case in cases:
        for fact in case.facts:
            assert any(fact.document == row.name and fact.quote in row.text for row in corpus.sections)


def test_runner_rejects_fake_proof_and_changed_sources(material):
    corpus = read_corpus(material)
    req = analyze(corpus, "Field assistant. Cover service inspections.", Stub())
    definition = Definition(name="Inspection", system_prompt="Quote originals.",
                            model=Stub.model, requirements=req)

    class FakeQuote(Stub):
        def ask(self, system, data, schema, limit=500):
            return schema(passage_ids=["P99"])

    reply = Runner(definition, corpus, FakeQuote()).ask("How many signed copies do service inspections require?")
    assert not reply.citations and reply.status == "refusal" and reply.validity_error
    case = Case(id="1", kind="answerable", question="Copies?", expected="answer", generated_by="test",
                facts=[Fact(document=corpus.sections[1].name, locator=corpus.sections[1].locator,
                            quote=corpus.sections[1].text)])
    assert judge(case, reply).failure == "hallucination"
    (material / "inspections.md").write_text("Changed evidence.")
    with pytest.raises(ValueError, match="differ"):
        Runner(definition, read_corpus(material), Stub())


def test_build_trace_and_existing_outputs(material, tmp_path):
    corpus = read_corpus(material)
    run = tmp_path / "build"
    report = build("Field assistant. Cover service inspections and dispatch acknowledgments.", corpus, Stub(), run)
    assert (run / "requirements.json").exists()
    assert (run / "agent.json").exists()
    assert (run / "evaluations.json").exists()
    assert (run / "iteration-log.json").exists()
    assert (run / "scorecards.json").exists()
    assert report.scorecards[-1].split == "holdout"
    assert max(card.iteration for card in report.scorecards) <= 3
    assert report.remaining == [issue for issue in report.remaining if issue["category"]]
    with pytest.raises(ValueError, match="already"):
        build("Field assistant. Cover service inspections.", corpus, Stub(), run)


def test_tools_enforce_permissions_and_numeric_limits():
    corpus = read_corpus(ROOT / "demos/fleet-spares/docs")
    index = Index(corpus.chunks(Chunking()))
    assert execute("/lookup MVR-204", [], index) is None
    assert execute("/lookup MVR-204", ["csv_lookup"], index).citations[0].locator == "Row 2"
    assert execute("/calc 3 * 48", ["calculator"], index).answer == "144"
    assert execute("/calc 1 / 0", ["calculator"], index).status == "clarify"
    assert execute("/weather 91, 0", ["weather"], index).status == "clarify"
    assert execute("/date", ["current_date"], index).answer.endswith(" (UTC)")
    with pytest.raises(ValueError):
        arithmetic("2 ** 100")


def test_budget_exhaustion_still_produces_an_honest_report(material, tmp_path):
    from forge.model import BudgetExhausted

    class OutOfBudget(Stub):
        def ask(self, system, data, schema, limit=500):
            raise BudgetExhausted("Budget reached before intake completed.")

    destination = tmp_path / "budget"
    report = build("Field assistant. Cover service inspections.", read_corpus(material), OutOfBudget(), destination)
    assert report.status == "budget"
    assert report.scorecards == []
    assert not (destination / "agent.json").exists()
    assert (destination / "report.json").is_file()


def test_model_failure_is_reported(material, tmp_path):
    from forge.model import ModelError

    class Offline(Stub):
        def ask(self, system, data, schema, limit=500):
            raise ModelError("Ollama unavailable.")

    destination = tmp_path / "offline"
    report = build("Field assistant. Cover service inspections.", read_corpus(material), Offline(), destination)
    assert report.status == "failed"
    assert report.stop_reason == "Ollama unavailable."
    assert (destination / "report.json").is_file()
