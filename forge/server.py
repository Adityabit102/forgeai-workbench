"""Local workbench API. Background jobs and artifacts are shared with the CLI."""

import base64
import hashlib
import hmac
import io
import json
import logging
import os
import secrets
import shutil
import threading
import uuid
import zipfile
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from html import escape
from pathlib import Path, PurePosixPath
from urllib.parse import urlparse

from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from forge.corpus import MAX_BYTES, MAX_FILES, SUPPORTED, read_corpus
from forge.factory import build, save
from forge.model import Budget, Provider, create_model, model_name
from forge.planning import analyze, validate_checkpoint
from forge.runner import Runner
from forge.schemas import Definition, Requirements

PROJECT = Path(__file__).resolve().parent.parent
ROOT = Path(os.getenv("FORGE_RUNS", str(PROJECT / "forge-runs")))
DEMO_ROOT = PROJECT / "demos"
PUBLIC = PROJECT / "frontend" / "dist"
PROVIDER: Provider = "groq" if os.getenv("FORGE_PROVIDER", "ollama") == "groq" else "ollama"
if os.getenv("FORGE_PROVIDER", PROVIDER) != PROVIDER:
    raise ValueError("FORGE_PROVIDER must be ollama or groq.")
MODEL = os.getenv("FORGE_MODEL", model_name(PROVIDER))
REVIEW_PASSWORD = os.getenv("FORGE_REVIEW_PASSWORD", "")
REVIEW_BASIC_SHA256 = os.getenv("FORGE_REVIEW_BASIC_SHA256", "").lower()
REVIEW_KEY = os.getenv("FORGE_REVIEW_SESSION_KEY", "").encode() or secrets.token_bytes(32)
REVIEW_FORM = os.getenv("FORGE_REVIEW_FORM_LOGIN") == "1"
REVIEW_AUTOFILL_PASSWORD = os.getenv("FORGE_REVIEW_AUTOFILL_PASSWORD", "")
if PROVIDER == "groq" and not (REVIEW_PASSWORD or REVIEW_BASIC_SHA256):
    raise ValueError("Hosted inference requires a reviewer password or its Basic credential checksum.")
REVIEW_COOKIE = "__Host-forge-review"
REVIEW_LOGIN = "/review-login"
REVIEW_HEADERS = {"Cache-Control": "private, no-store", "X-Robots-Tag": "noindex, nofollow"}
DEMOS = {
    "shore-people": {"title": "Shore people policy", "category": "People operations",
                     "description": "Leave, hybrid work and reimbursement policies for shore staff."},
    "fleet-spares": {"title": "Fleet spares desk", "category": "Procurement",
                     "description": "A parts catalogue and vendor terms for a vessel purchasing team."},
}
ARTIFACTS = {
    "requirements.json": "Structured requirements",
    "agent.json": "Runnable agent definition",
    "evaluations.json": "Generated evaluation set",
    "iteration-log.json": "Targeted changes",
    "scorecards.json": "Iteration scorecards",
    "report.json": "Machine-readable report",
    "REPORT.md": "Quality report",
}
pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="forge-build")
lock = threading.RLock()
live: dict[str, dict] = {}

app = FastAPI(title="ForgeAI Workbench", version="1.0.0", docs_url="/api/docs", openapi_url="/api/openapi.json")


class Approval(BaseModel):
    scope: str = Field(min_length=1, max_length=700)
    audience: str = Field(min_length=1, max_length=160)
    tone: str = Field(min_length=1, max_length=160)
    answers: list[str] = Field(default_factory=list, max_length=5)


class ChatInput(BaseModel):
    question: str = Field(min_length=1, max_length=1200)


def review_signature(session: str) -> str:
    return hmac.new(REVIEW_KEY, session.encode(), hashlib.sha256).hexdigest()


def existing_review_session(request: Request) -> str | None:
    session, _, signature = request.cookies.get(REVIEW_COOKIE, "").partition(".")
    if len(session) == 32 and all(char in "0123456789abcdef" for char in session):
        if hmac.compare_digest(signature.encode(), review_signature(session).encode()):
            return session
    return None


def review_enabled() -> bool:
    return bool(REVIEW_PASSWORD or REVIEW_BASIC_SHA256)


def valid_review_credentials(header: str) -> bool:
    scheme, _, supplied = header.partition(" ")
    if scheme.lower() != "basic":
        return False
    encoded = supplied.encode()
    if REVIEW_BASIC_SHA256:
        return hmac.compare_digest(hashlib.sha256(encoded).hexdigest(), REVIEW_BASIC_SHA256)
    expected = base64.b64encode(f"reviewer:{REVIEW_PASSWORD}".encode())
    return hmac.compare_digest(encoded, expected)


def set_review_cookie(response: Response, session: str) -> None:
    response.set_cookie(REVIEW_COOKIE, f"{session}.{review_signature(session)}",
                        secure=True, httponly=True, samesite="none" if REVIEW_FORM else "lax", max_age=7 * 86400)
    if REVIEW_FORM:
        # The Space is embedded cross-site in the Hugging Face Hub.
        response.headers["set-cookie"] += "; Partitioned"


@app.middleware("http")
async def local_guard(request: Request, call_next):
    if request.method in {"POST", "PUT", "PATCH", "DELETE"}:
        origin = request.headers.get("origin")
        if origin and urlparse(origin).netloc != request.headers.get("host"):
            return Response("Open the workbench to submit this request.", status_code=403, headers=REVIEW_HEADERS)
    length = request.headers.get("content-length")
    if length and length.isnumeric() and int(length) > MAX_BYTES + 250_000:
        return Response("The document set exceeds 20 MB.", status_code=413, headers=REVIEW_HEADERS)
    review_session = None
    new_session = False
    path = request.url.path
    review_page_asset = request.method in {"GET", "HEAD"} and (path.startswith("/assets/") or path == "/forge-mark.svg")
    public_review_route = REVIEW_FORM and (path == REVIEW_LOGIN or review_page_asset)
    if review_enabled() and not public_review_route:
        review_session = existing_review_session(request)
        if not ((REVIEW_FORM and review_session) or valid_review_credentials(request.headers.get("authorization", ""))):
            if REVIEW_FORM and request.method == "GET" and "text/html" in request.headers.get("accept", ""):
                return RedirectResponse(REVIEW_LOGIN, status_code=303, headers=REVIEW_HEADERS)
            headers = dict(REVIEW_HEADERS)
            if not REVIEW_FORM:
                headers["WWW-Authenticate"] = 'Basic realm="ForgeAI review", charset="UTF-8"'
            return Response("ForgeAI reviewer sign-in is required.", status_code=401, headers=headers)
        if review_session is None:
            review_session = secrets.token_hex(16)
            new_session = True
    request.state.review_session = review_session
    response = await call_next(request)
    if review_enabled():
        response.headers.update(REVIEW_HEADERS)
    if new_session:
        set_review_cookie(response, review_session)
    return response


def review_login_page(error: bool = False) -> HTMLResponse:
    index = PUBLIC / "index.html"
    if not index.is_file():
        return HTMLResponse("Build the frontend before starting reviewer sign-in.", status_code=503)
    mode = "invalid" if error else "login"
    autofill_field = ""
    if REVIEW_AUTOFILL_PASSWORD:
        basic = base64.b64encode(f"reviewer:{REVIEW_AUTOFILL_PASSWORD}".encode()).decode()
        if valid_review_credentials(f"Basic {basic}"):
            autofill_field = f' data-review-autofill="{escape(REVIEW_AUTOFILL_PASSWORD)}"'
    markup = index.read_text(encoding="utf-8").replace(
        '<div id="root"></div>',
        f'<div id="root" data-review="{mode}"{autofill_field}></div>'
        '<noscript>Enable JavaScript to sign in to ForgeAI.</noscript>',
    )
    markup = markup.replace("<title>ForgeAI Workbench</title>", "<title>Reviewer sign-in · ForgeAI</title>")
    return HTMLResponse(markup, status_code=401 if error else 200)


if REVIEW_FORM and review_enabled():
    @app.get(REVIEW_LOGIN, include_in_schema=False)
    def show_review_login():
        return review_login_page()

    @app.post(REVIEW_LOGIN, include_in_schema=False)
    def submit_review_login(request: Request, username: str = Form(max_length=100), password: str = Form(max_length=500)):
        wants_json = "application/json" in request.headers.get("accept", "")
        credential = base64.b64encode(f"{username}:{password}".encode()).decode()
        if not valid_review_credentials(f"Basic {credential}"):
            if wants_json:
                return JSONResponse({"detail": "The username or password was incorrect. Try again."}, status_code=401)
            return review_login_page(error=True)
        destination = "/?opening=1"
        response = JSONResponse({"next": destination}) if wants_json else RedirectResponse(destination, status_code=303)
        set_review_cookie(response, secrets.token_hex(16))
        return response


def read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else None


def locations(run_id: str) -> tuple[Path, Path]:
    if run_id in DEMOS:
        folder = DEMO_ROOT / run_id
        hosted_run = DEMO_ROOT / "groq" / run_id / "run"
        if PROVIDER == "groq" and (hosted_run / "report.json").is_file():
            return hosted_run, folder / "docs"
        return folder / "run", folder / "docs"
    if len(run_id) != 12 or any(c not in "0123456789abcdef" for c in run_id):
        raise HTTPException(404, "Run not found.")
    directory = ROOT / run_id
    if not (directory / "meta.json").is_file():
        raise HTTPException(404, "Run not found.")
    return directory / "artifacts", directory / "documents"


def can_review(run_id: str, session: str | None) -> bool:
    if session is None or run_id in DEMOS:
        return True
    metadata = read_json(ROOT / run_id / "meta.json")
    return metadata is not None and metadata.get("review_session") == session


def review_locations(request: Request, run_id: str) -> tuple[Path, Path]:
    paths = locations(run_id)
    if not can_review(run_id, request.state.review_session):
        raise HTTPException(404, "Run not found.")
    return paths


def update(run_id: str, **values) -> None:
    with lock:
        entry = live[run_id]
        entry.update(values)
        if "state" in values or "error" in values:
            journal = {key: val for key, val in entry.items() if key != "events"}
            save(ROOT / run_id, "meta.json", journal)


def progress_for(run_id: str):
    def progress(stage: str, message: str, data: dict):
        with lock:
            entry = live[run_id]
            event = {"stage": stage, "message": message, **data}
            entry["progress"] = event
            entry["events"].append(event)
            del entry["events"][:-120]
    return progress


def details(run_id: str, *, compact: bool = False) -> dict:
    artifacts, documents = locations(run_id)
    with lock:
        if run_id in DEMOS:
            meta = {"id": run_id, "state": "completed", "demo": run_id,
                    "created_at": None, "events": [], "progress": None, **DEMOS[run_id]}
        else:
            meta = read_json(ROOT / run_id / "meta.json") or {}
            if run_id in live:
                meta.update(live[run_id])
                meta["events"] = list(meta["events"])
            elif meta.get("state") in {"queued", "running", "inspecting"}:
                meta.update(state="failed", error="The server stopped before finishing. Start a new run with the same sources.")
    report = read_json(artifacts / "report.json")
    if report:
        state = "failed" if report["status"] == "failed" else "completed"
        meta.update(state=state, status=report["status"])
        if state == "failed":
            meta["error"] = report["stop_reason"]
    definition = read_json(artifacts / "agent.json")
    scores = (report or {}).get("scorecards", read_json(artifacts / "scorecards.json") or [])
    selected = (report or {}).get("selected_iteration", 0)
    notes = read_json(artifacts / "requirements.json") or read_json(artifacts.parent / "checkpoint.json")
    if definition and run_id not in DEMOS:
        meta["title"] = definition["name"]
    latest = next((row for row in reversed(scores) if row["split"] == "repair" and row["iteration"] == selected), None)
    held = next((row for row in reversed(scores) if row["split"] == "holdout" and row["iteration"] == selected), None)
    common = {key: meta.get(key) for key in ("id", "title", "state", "status", "demo", "created_at", "category", "error")}
    runnable = bool(definition and definition.get("provider", "ollama") == PROVIDER)
    common.update(score=latest, holdout=held, ready=bool(definition), runnable=runnable)
    if compact:
        return common
    cases = read_json(artifacts / "evaluations.json") or []
    traces = {}
    for split in ("repair", "holdout"):
        for row in read_json(artifacts / "iterations" / f"{selected:02}-{split}.json") or []:
            traces[row["case"]["id"]] = {key: row[key] for key in ("passed", "failure", "reason", "grounded", "correct", "refusal_ok")}
    files = [
        {"name": path.relative_to(documents).as_posix(), "size": path.stat().st_size}
        for path in sorted(documents.rglob("*")) if path.is_file()
    ]
    common.update(
        requirements=notes, definition=definition, scorecards=scores, report=report, progress=meta.get("progress"),
        events=meta.get("events", []), settings=meta.get("settings"),
        changes=read_json(artifacts / "iteration-log.json") or [],
        cases=[{"case": case, "result": traces.get(case["id"])} for case in cases],
        artifacts=[{"file": name, "label": label, "size": (artifacts / name).stat().st_size}
                   for name, label in ARTIFACTS.items() if (artifacts / name).is_file()],
        files=files,
    )
    return common


@app.get("/api/workspace")
def workspace():
    model = create_model(PROVIDER, MODEL)
    try:
        return {
            "model": MODEL, "provider": PROVIDER, "online": model.available(), "review_mode": review_enabled(),
            "evidence_viewer": os.getenv("FORGE_EVIDENCE_VIEWER") == "1",
            "demos": [
                {"id": key, **meta, "brief": (DEMO_ROOT / key / "brief.txt").read_text().strip(),
                 "files": [{"name": path.name, "size": path.stat().st_size}
                           for path in sorted((DEMO_ROOT / key / "docs").iterdir())]}
                for key, meta in DEMOS.items() if (DEMO_ROOT / key / "brief.txt").is_file()
            ],
        }
    finally:
        model.close()


@app.get("/api/runs")
def runs(request: Request):
    session = request.state.review_session
    created = sorted((item for item in ROOT.glob("*/meta.json") if can_review(item.parent.name, session)),
                     key=lambda item: item.stat().st_ctime, reverse=True)
    ids = [item.parent.name for item in created[:50]] + [
        run_id for run_id in DEMOS if (locations(run_id)[0] / "report.json").is_file()
    ]
    return [details(item, compact=True) for item in ids]


@app.get("/api/runs/{run_id}")
def run(run_id: str, request: Request):
    review_locations(request, run_id)
    return details(run_id)


def safe_upload_name(filename: str) -> str:
    path = PurePosixPath(filename.replace("\\", "/"))
    if (not path.parts or path.is_absolute() or any(part.startswith(".") or ":" in part for part in path.parts)
            or any(ord(c) < 32 for c in filename) or len(filename) > 240 or path.suffix.lower() not in SUPPORTED):
        raise ValueError("Upload PDF, CSV, Markdown or TXT files with standard relative names.")
    return path.as_posix()


def work(run_id: str, approval: Approval | None = None):
    artifacts, documents = locations(run_id)
    info = read_json(ROOT / run_id / "meta.json")
    config = info["settings"]
    model = create_model(PROVIDER, MODEL, Budget(tokens=config["tokens"], seconds=config["seconds"]))
    progress = progress_for(run_id)
    try:
        corpus = read_corpus(documents)
        requirement = None
        if config["checkpoint"]:
            checkpoint = artifacts.parent / "checkpoint.json"
            if approval is None:
                update(run_id, state="inspecting")
                progress("intake", "Inspecting the evidence for the checkpoint", {})
                requirement = analyze(corpus, info["brief"], model)
                save(checkpoint.parent, checkpoint.name, requirement)
                update(run_id, state="review")
                return
            previous = Requirements.model_validate_json(checkpoint.read_text(encoding="utf-8"))
            requirement = previous
            answers = [answer.strip()[:500] for answer in approval.answers[:len(previous.questions)]]
            if any(answers):
                requirement = analyze(corpus, info["brief"], model, answers)
            modified = {
                field: getattr(approval, field).strip() if getattr(approval, field).strip() != getattr(previous, field)
                else getattr(requirement, field)
                for field in ("scope", "audience", "tone")
            }
            requirement = validate_checkpoint(requirement.model_copy(update={
                **modified, "questions": previous.questions, "answers": answers,
            }), requirement, corpus)
        update(run_id, state="running")
        report = build(info["brief"], corpus, model, artifacts, requirements=requirement,
                       iterations=config["iterations"], progress=progress)
        state = "failed" if report.status == "failed" else "completed"
        update(run_id, state=state, status=report.status)
    except (OSError, ValueError, RuntimeError) as exc:
        update(run_id, state="failed", error=str(exc))
    except Exception:
        logging.getLogger(__name__).exception("Unexpected build failure")
        update(run_id, state="failed", error="The build could not finish. Check the server logs for details.")
    finally:
        model.close()


@app.post("/api/runs", status_code=202)
async def start_run(
    request: Request,
    brief: str = Form(min_length=15, max_length=3000),
    files: list[UploadFile] = File(default=[]),
    demo: str = Form(default=""),
    checkpoint: bool = Form(default=False),
    iterations: int = Form(default=3, ge=0, le=3),
    tokens: int = Form(default=180_000, ge=500, le=500_000),
    seconds: int = Form(default=600, ge=1, le=1800),
):
    if len(brief.strip()) < 15:
        raise HTTPException(422, "Describe the agent in at least 15 characters.")
    if demo and demo not in DEMOS:
        raise HTTPException(422, "Select an available demo.")
    if not files and not demo:
        raise HTTPException(422, "Add at least one source document.")
    probe = create_model(PROVIDER, MODEL)
    try:
        if not probe.available():
            guidance = ("The hosted Groq model is offline. Check the server's Groq credentials."
                        if PROVIDER == "groq" else f"Start Ollama and run ollama pull {MODEL}.")
            raise HTTPException(503, guidance)
    finally:
        probe.close()
    run_id = uuid.uuid4().hex[:12]
    folder = ROOT / run_id
    documents = folder / "documents"
    documents.mkdir(parents=True, exist_ok=False)
    try:
        if demo:
            shutil.copytree(DEMO_ROOT / demo / "docs", documents, dirs_exist_ok=True)
        existing = list(documents.rglob("*"))
        if len(files) + sum(path.is_file() for path in existing) > MAX_FILES:
            raise ValueError(f"Add at most {MAX_FILES} sources.")
        size = sum(path.stat().st_size for path in existing if path.is_file())
        seen = {path.relative_to(documents).as_posix().casefold() for path in existing if path.is_file()}
        for item in files:
            name = safe_upload_name(item.filename or "")
            if name.casefold() in seen:
                raise ValueError(f"A source named {name} is already in this run.")
            seen.add(name.casefold())
            path = documents / name
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("xb") as stream:
                while data := await item.read(1024 * 1024):
                    size += len(data)
                    if size > MAX_BYTES:
                        raise ValueError("The document set exceeds 20 MB.")
                    stream.write(data)
    except (ValueError, OSError) as exc:
        shutil.rmtree(folder, ignore_errors=True)
        raise HTTPException(422, str(exc)) from exc
    finally:
        for item in files:
            await item.close()
    with lock:
        live[run_id] = {}
        update(run_id, id=run_id, state="queued", brief=brief.strip(), title=DEMOS[demo]["title"] if demo else "Untitled build",
               demo=demo or None, created_at=datetime.now(timezone.utc).isoformat(), events=[],
               review_session=request.state.review_session,
               settings={"checkpoint": checkpoint, "iterations": iterations, "tokens": tokens, "seconds": seconds})
    pool.submit(work, run_id)
    return {"id": run_id}


@app.post("/api/runs/{run_id}/continue", status_code=202)
def continue_run(run_id: str, approval: Approval, request: Request):
    review_locations(request, run_id)
    if run_id in DEMOS or any(not getattr(approval, field).strip() for field in ("scope", "audience", "tone")):
        raise HTTPException(422, "Enter scope, audience and tone for a reviewable build.")
    with lock:
        meta = details(run_id, compact=True)
        if meta["state"] != "review":
            raise HTTPException(409, "This build is not awaiting review.")
        live.setdefault(run_id, {**read_json(ROOT / run_id / "meta.json"), "events": []})
        update(run_id, state="queued")
        pool.submit(work, run_id, approval)
    return {"id": run_id}


@app.post("/api/runs/{run_id}/chat")
def chat(run_id: str, body: ChatInput, request: Request):
    artifacts, documents = review_locations(request, run_id)
    agent = artifacts / "agent.json"
    if not agent.is_file():
        raise HTTPException(409, "This run has no compiled agent yet.")
    definition = Definition.model_validate_json(agent.read_text())
    if definition.provider != PROVIDER:
        raise HTTPException(409, "This archived agent uses a different model provider. Start a new build to chat here.")
    model = create_model(definition.provider, definition.model, Budget(seconds=55, tokens=16_000))
    try:
        reply = Runner(definition, read_corpus(documents), model).ask(body.question)
        return reply.model_dump(exclude={"retrieved", "attempted", "validity_error"})
    except RuntimeError as exc:
        raise HTTPException(503, str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    finally:
        model.close()


@app.get("/api/runs/{run_id}/artifacts/{filename}")
def artifact(run_id: str, filename: str, request: Request):
    artifacts, _ = review_locations(request, run_id)
    path = artifacts / filename
    if filename not in ARTIFACTS or not path.is_file():
        raise HTTPException(404, "Artifact not found.")
    return FileResponse(path, filename=filename)


@app.get("/api/runs/{run_id}/archive")
def archive(run_id: str, request: Request):
    artifacts, _ = review_locations(request, run_id)
    if not artifacts.is_dir() or not (artifacts / "agent.json").is_file():
        raise HTTPException(409, "There are no generated artifacts to export yet.")
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, mode="w", compression=zipfile.ZIP_DEFLATED) as output:
        for path in sorted(artifacts.rglob("*")):
            if path.is_file() and not path.name.startswith("."):
                output.write(path, path.relative_to(artifacts).as_posix())
    return Response(buffer.getvalue(), media_type="application/zip",
                    headers={"Content-Disposition": f'attachment; filename="forgeai-{run_id}.zip"'})


if (PUBLIC / "assets").is_dir():
    app.mount("/assets", StaticFiles(directory=PUBLIC / "assets"), name="assets")


@app.get("/")
def frontend():
    if not (PUBLIC / "index.html").is_file():
        return Response("Build the UI with cd frontend && npm ci && npm run build, or start Vite in development mode.", media_type="text/plain")
    return FileResponse(PUBLIC / "index.html")


@app.get("/forge-mark.svg")
def mark():
    return FileResponse(PUBLIC / "forge-mark.svg", media_type="image/svg+xml")
