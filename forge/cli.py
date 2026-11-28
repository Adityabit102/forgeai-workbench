"""Command-line entry points for unattended builds, the checkpoint and generic chat."""

import argparse
import json
import sys
import time
from pathlib import Path

from pydantic import TypeAdapter

from forge.corpus import read_corpus
from forge.factory import build, regress, save
from forge.model import Budget, ModelError, create_model
from forge.planning import analyze, validate_checkpoint
from forge.runner import Runner
from forge.schemas import Case, Definition, Requirements, Result


def parser() -> argparse.ArgumentParser:
    root = argparse.ArgumentParser(prog="forgeai", description="Build and verify a document agent.")
    sub = root.add_subparsers(dest="command", required=True)
    run = sub.add_parser("build", help="Build an agent and save all evidence")
    brief = run.add_mutually_exclusive_group(required=True)
    brief.add_argument("--brief")
    brief.add_argument("--brief-file", type=Path)
    run.add_argument("--docs", type=Path, required=True)
    run.add_argument("--out", type=Path, required=True)
    run.add_argument("--provider", choices=("ollama", "groq"), default="ollama")
    run.add_argument("--model")
    run.add_argument("--iterations", type=int, choices=range(4), default=3)
    run.add_argument("--seconds", type=int, default=600)
    run.add_argument("--tokens", type=int, default=180_000)
    run.add_argument("--interview", action="store_true", help="Answer up to five questions and review the editable requirements")
    chat = sub.add_parser("chat", help="Chat with any generated definition")
    chat.add_argument("--agent", type=Path, required=True)
    chat.add_argument("--docs", type=Path, required=True)
    chat.add_argument("--question")
    chat.add_argument("--json", action="store_true")
    regression = sub.add_parser("regress", help="Replay previously generated tests against a rebuilt agent")
    regression.add_argument("--agent", type=Path, required=True)
    regression.add_argument("--docs", type=Path, required=True)
    regression.add_argument("--baseline", type=Path, required=True)
    regression.add_argument("--out", type=Path, required=True)
    sub.add_parser("serve", help="Start the local API and serve the built frontend").add_argument("--port", type=int, default=8000)
    return root


def announce(stage: str, message: str, data: dict) -> None:
    if "completed" not in data or data["completed"] in {1, data["total"]} or data["completed"] % 5 == 0:
        print(f"[{stage}] {message}", file=sys.stderr, flush=True)


def display(reply, as_json: bool) -> None:
    print(reply.model_dump_json(indent=2) if as_json else reply.answer)
    if reply.citations and not as_json:
        for cite in reply.citations:
            print(f"  ↳ {cite.document} · {cite.locator}")


def run_build(args) -> int:
    brief = (args.brief or args.brief_file.read_text(encoding="utf-8")).strip()
    if not 15 <= len(brief) <= 3000:
        raise ValueError("The brief must contain 15–3,000 characters.")
    if args.seconds < 1 or args.tokens < 500:
        raise ValueError("Use a positive time budget and at least 500 tokens.")
    corpus = read_corpus(args.docs)
    model = create_model(args.provider, args.model, Budget(seconds=args.seconds, tokens=args.tokens))
    try:
        requirements = None
        if args.interview:
            # Human review time is outside the unattended model budget.
            with_seconds = model.budget.second_limit
            initial = analyze(corpus, brief, model)
            answers = [input(f"Q{i + 1}. {question}\n> ").strip()[:500]
                       for i, question in enumerate(initial.questions)]
            requirements = analyze(corpus, brief, model, answers) if any(answers) else initial
            if answers and any(answers):
                requirements = requirements.model_copy(update={"questions": initial.questions})
            checkpoint = args.out.parent / f"{args.out.name}-checkpoint.json"
            if checkpoint.exists():
                raise ValueError(f"Checkpoint already exists: {checkpoint}")
            save(checkpoint.parent, checkpoint.name, requirements)
            if input(f"Review or edit {checkpoint}. Type yes to approve: ").strip().lower() != "yes":
                print("Build stopped at requirements review.")
                return 1
            requirements = validate_checkpoint(Requirements.model_validate_json(checkpoint.read_text()), requirements, corpus)
            model.budget.started = time.monotonic()
            model.budget.second_limit = with_seconds
        report = build(brief, corpus, model, args.out, requirements=requirements,
                       iterations=args.iterations, progress=announce)
        print(f"{report.status.upper()} · {args.out / 'REPORT.md'}")
        return 0 if report.status != "failed" and (args.out / "agent.json").exists() else 2
    finally:
        model.close()


def main() -> int:
    args = parser().parse_args()
    try:
        if args.command == "serve":
            import uvicorn
            uvicorn.run("forge.server:app", host="127.0.0.1", port=args.port)
            return 0
        if args.command == "build":
            return run_build(args)
        definition = Definition.model_validate_json(args.agent.read_text(encoding="utf-8"))
        corpus = read_corpus(args.docs)
        model = create_model(definition.provider, definition.model)
        try:
            if args.command == "regress":
                old_cases = TypeAdapter(list[Case]).validate_json((args.baseline / "evaluations.json").read_text())
                report = json.loads((args.baseline / "report.json").read_text())
                selected = report["selected_iteration"]
                baseline = []
                for split in ("repair", "holdout"):
                    trace = args.baseline / "iterations" / f"{selected:02}-{split}.json"
                    if trace.exists():
                        baseline.extend(TypeAdapter(list[Result]).validate_json(trace.read_text()))
                result = regress(definition, corpus, old_cases, model, baseline, announce)
                save(args.out.parent, args.out.name, result)
                print(f"{result['score']['passed']}/{result['score']['total']} old cases passed · {args.out}")
                if result["regressions"]:
                    print(f"Newly failing cases: {', '.join(result['regressions'])}")
                return 0
            runner = Runner(definition, corpus, model)
            if args.question:
                display(runner.ask(args.question), args.json)
                return 0
            print(f"{definition.name} · /quit to exit")
            while True:
                try:
                    question = input("> ").strip()
                except EOFError:
                    break
                if question == "/quit":
                    break
                if question:
                    display(runner.ask(question), args.json)
            return 0
        finally:
            model.close()
    except (OSError, ValueError, ModelError) as exc:
        print(f"ForgeAI: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
