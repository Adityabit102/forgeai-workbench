"""Orchestrate an auditable build, with baseline plus at most three targeted repairs."""

import json
import os
from collections import Counter
from pathlib import Path
from typing import Callable

from pydantic import BaseModel

from forge.corpus import Corpus, normalized
from forge.evaluation import generate, judge, score
from forge.model import BudgetExhausted, ModelError, Model
from forge.planning import analyze, compile_definition
from forge.runner import Runner
from forge.schemas import Case, Change, Definition, Report, Requirements, Result, Retrieval, Score, Source

Progress = Callable[[str, str, dict], None]


def quiet(_stage: str, _message: str, _data: dict) -> None:
    pass


def save(folder: Path, name: str, data) -> None:
    payload = data
    if isinstance(data, BaseModel):
        payload = data.model_dump(mode="json")
    elif isinstance(data, list):
        payload = [row.model_dump(mode="json") if isinstance(row, BaseModel) else row for row in data]
    path = folder / name
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(f".{path.name}.tmp")
    temp.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    os.replace(temp, path)


def lift(definition: Definition, failed: list[Result]) -> tuple[Definition, list[str]]:
    kinds = Counter(result.failure for result in failed)
    configs = definition.retrieval
    text = definition.system_prompt
    changes = []
    if kinds["retrieval_miss"] and configs.top_k < 10:
        new = Retrieval(top_k=min(10, configs.top_k + 3), per_source_limit=min(6, configs.per_source_limit + 2), diversify=True, decompose=configs.decompose)
        changes.append(f"Retrieval top_k {configs.top_k} → {new.top_k}, per-document limit "
                       f"{configs.per_source_limit} → {new.per_source_limit}; diversify across documents.")
        configs = new
    if not configs.decompose and any(result.case.kind == "cross_document" for result in failed):
        configs = configs.model_copy(update={"decompose": True})
        changes.append("Evaluate independent question clauses against their referenced documents before combining citations.")
    edits = {
        "prompt_defect": "For combined questions, handle each clause independently and select one complete, relevant passage ID per clause.",
        "hallucination": "Select only IDs listed under passages. Use an empty list if the listed text does not directly support the answer.",
        "wrong_refusal": "Check every supplied passage before declining. If a passage explicitly resolves the requested topic, include its ID.",
    }
    for kind, addition in edits.items():
        if kinds[kind] and addition not in text:
            text += "\n" + addition
            changes.append(f"Prompt rule for {kind.replace('_', ' ')}: {addition}")
    return definition.model_copy(update={"retrieval": configs, "system_prompt": text}), changes


def evaluate(definition: Definition, corpus: Corpus, model: Model, cases: list[Case],
             stage: str, progress: Progress, publish_result=None) -> list[Result]:
    runner = Runner(definition, corpus, model)
    results = []
    for index, case in enumerate(cases, 1):
        if model.budget.remaining_seconds <= 0:
            raise BudgetExhausted("The run time limit was reached during evaluation.")
        results.append(judge(case, runner.ask(case.question)))
        if publish_result:
            publish_result(results)
        progress(stage, f"Scored {index} of {len(cases)} cases", {
            "completed": index, "total": len(cases), "passed": sum(row.passed for row in results),
        })
    return results


def build(brief: str, corpus: Corpus, model: Model, folder: Path, *,
          requirements: Requirements | None = None, iterations: int = 3,
          progress: Progress = quiet) -> Report:
    folder.mkdir(parents=True, exist_ok=True)
    claimed = folder / ".run"
    try:
        with claimed.open("x", encoding="utf-8") as lock:
            lock.write("ForgeAI run\n")
    except FileExistsError as exc:
        raise ValueError("This output directory already contains a run. Choose an unused directory.") from exc
    if any(folder.glob("*.json")):
        claimed.unlink()
        raise ValueError("This output directory already contains artifacts. Choose an unused directory.")
    scores: list[Score] = []
    changes: list[Change] = []
    cases: list[Case] = []
    best: Definition | None = None
    chosen, active = 0, 0
    best_results, holdout_results = [], []
    outstanding: Change | None = None
    notes = [
        "The judge checks response status, exact quote provenance and expected fact spans. It reads no candidate prompt and has no preference for a model or longer answer.",
        "A related quote can still be semantically incomplete. Constrained extracts and fixture checks do not measure all paraphrases, adversarial cases, or production accuracy.",
        "Holdout cases are excluded from repairs. They share the source corpus but use separate questions.",
    ]
    stop = "Repair iteration limit reached."
    status = "limited"
    try:
        progress("intake", "Inspecting source coverage", {})
        requirements = requirements or analyze(corpus, brief, model)
        save(folder, "requirements.json", requirements)
        notes.extend(requirements.notes)
        progress("intake", f"Intake is {requirements.status}", {"gaps": requirements.gaps})
        progress("definition", "Compiling the agent and tool permissions", {})
        best = compile_definition(requirements, model)
        save(folder, "agent.json", best)
        save(folder, "iterations/00-definition.json", best)
        progress("evaluations", "Generating document-backed cases", {})
        cases, generation_notes = generate(corpus, requirements, model)
        notes.extend(generation_notes)
        save(folder, "evaluations.json", cases)
        repair = [case for case in cases if case.split == "repair"]
        held = [case for case in cases if case.split == "holdout"]

        def run_round(definition: Definition, index: int, split: str, selected: list[Case]) -> list[Result]:
            stage = f"{split}-{index}"
            filename = f"iterations/{index:02}-{split}.json"
            rows = evaluate(definition, corpus, model, selected, stage, progress,
                            lambda rows: save(folder, filename, rows))
            scorecard = score(rows, index, split)
            scores.append(scorecard)
            save(folder, "scorecards.json", scores)
            return rows

        best_results = run_round(best, 0, "repair", repair)
        for active in range(1, min(max(iterations, 0), 3) + 1):
            failed = [row for row in best_results if not row.passed]
            if not failed:
                stop = "All repair cases passed."
                break
            candidate, edits = lift(best, failed)
            if not edits:
                stop = "No additional targeted repair was available."
                break
            explanation = ", ".join(f"{count} {kind.replace('_', ' ')}"
                                    for kind, count in Counter(row.failure for row in failed).items())
            outstanding = Change(iteration=active, changes=edits, why=explanation,
                                 case_ids=[row.case.id for row in failed], before=len(repair) - len(failed),
                                 after=None, total=len(repair), accepted=False)
            changes.append(outstanding)
            save(folder, "iteration-log.json", changes)
            save(folder, f"iterations/{active:02}-definition.json", candidate)
            progress("repair", f"Applying targeted repair {active}", {"changes": edits})
            attempted = run_round(candidate, active, "repair", repair)
            after = sum(row.passed for row in attempted)
            outstanding.after = after
            outstanding.accepted = after > outstanding.before
            save(folder, "iteration-log.json", changes)
            if outstanding.accepted:
                best, chosen, best_results = candidate, active, attempted
                save(folder, "agent.json", best)
            else:
                stop = "Repair produced no net gain. The previous definition was retained."
                break
            outstanding = None
        if all(row.passed for row in best_results):
            stop = "All repair cases passed."
        progress("holdout", "Checking unseen evaluation questions", {})
        holdout_results = run_round(best, chosen, "holdout", held)
        if requirements.status == "blocked":
            status = "blocked"
            stop = "Intake could not substantiate the requested scope. The definition refuses unsupported queries."
        elif requirements.gaps or any(not row.passed for row in best_results + holdout_results):
            status = "limited"
        else:
            status = "passed"
    except BudgetExhausted as exc:
        status, stop = "budget", str(exc)
        notes.append("Incomplete rounds are saved as traces and excluded from completed scorecards.")
    except ModelError as exc:
        status, stop = "failed", str(exc)
        notes.append("The model stopped responding before all checks finished. Any completed traces and definitions are preserved.")
    finally:
        save(folder, "iteration-log.json", changes)
        save(folder, "scorecards.json", scores)
    remaining = [{"case_id": row.case.id, "split": row.case.split, "category": row.failure or "",
                  "reason": row.reason, "question": row.case.question}
                 for row in best_results + holdout_results if not row.passed]
    scored = {row.case.id for row in best_results + holdout_results}
    if status in {"budget", "failed"}:
        remaining.extend({"case_id": case.id, "split": case.split, "category": "unscored",
                          "reason": "The run ended before this case was scored on the retained definition.",
                          "question": case.question} for case in cases if case.id not in scored)
    report = Report(model=model.model, provider=model.provider, status=status, stop_reason=stop,
                    scorecards=scores, selected_iteration=chosen, remaining=remaining,
                    notes=notes, budget=model.budget.metrics())
    save(folder, "report.json", report)
    (folder / "REPORT.md").write_text(report_markdown(report, requirements, best), encoding="utf-8")
    progress("complete", "Build complete", {"status": status})
    return report


def report_markdown(report: Report, requirements: Requirements | None, definition: Definition | None) -> str:
    title = definition.name if definition else "ForgeAI build"
    lines = [f"# {title}", "", f"**Status** {report.status} · **Model** `{report.model}` ({report.provider})",
             "", report.stop_reason, "", "## Coverage", ""]
    lines.append(f"Supported: {', '.join(topic.name for topic in requirements.must_answer) or 'none'}."
                 if requirements else "Intake did not finish.")
    if requirements and requirements.gaps:
        lines.append(f"Excluded gaps: {', '.join(requirements.gaps)}.")
    if definition:
        lines.append(f"Enabled tools: {', '.join(definition.tools) or 'none'}.")
    lines.extend(["", "## Scorecards", "", "| Split | Iteration | Passed | Total |", "|---|---:|---:|---:|"])
    lines.extend(f"| {row.split} | {row.iteration} | {row.passed} | {row.total} |" for row in report.scorecards)
    lines.extend(["", f"Retained iteration: {report.selected_iteration}.", "", "## Remaining issues", ""])
    lines.extend([f"- {row['case_id']} · {row['category']} · {row['reason']} Question: {row['question']}"
                  for row in report.remaining] or ["- No failed cases in the completed rounds for the retained definition."])
    lines.extend(["", "## Interpretation", "", *(f"- {note}" for note in report.notes)])
    lines.extend(["", "## Model usage", "", f"- {report.budget['calls']} calls / {report.budget['input_tokens']} input tokens / "
                  f"{report.budget['output_tokens']} output tokens / {report.budget['seconds']} seconds."])
    return "\n".join(lines) + "\n"


def regress(definition: Definition, corpus: Corpus, old_cases: list[Case], model: Model,
            baseline: list[Result], progress: Progress = quiet) -> dict:
    results = evaluate(definition, corpus, model, old_cases, "regression", progress)
    previous = {result.case.id: result.passed for result in baseline}
    sections: dict[str, list[Source]] = {}
    for section in corpus.sections:
        sections.setdefault(section.name, []).append(section)
    source_drift = []
    for case in old_cases:
        for fact in case.facts:
            found = [section.locator for section in sections.get(fact.document, [])
                     if normalized(fact.quote) in normalized(section.text)]
            if fact.locator not in found:
                source_drift.append({"case_id": case.id, "document": fact.document, "old_locator": fact.locator,
                                     "old_quote": fact.quote, "new_locators": found,
                                     "kind": "relocated" if found else "assertion_absent"})
    return {
        "score": score(results, 0, "regression").model_dump(mode="json"),
        "regressions": [row.case.id for row in results if not row.passed and previous.get(row.case.id) is True],
        "recoveries": [row.case.id for row in results if row.passed and previous.get(row.case.id) is False],
        "uncompared": [row.case.id for row in results if row.case.id not in previous],
        "source_drift": source_drift,
        "results": [row.model_dump(mode="json") for row in results],
    }
