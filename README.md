# ForgeAI Workbench

**[Watch the 5:20 walkthrough](https://drive.google.com/file/d/1gQ0FcUcgqscQLVVujctwYg0gQdm9M8lw/view?usp=sharing)** · **[Open the hosted app](https://adityabit102-forgeai-review.hf.space/)**

In the hosted app, select **Autofill reviewer credentials**, then **Sign in**.

ForgeAI takes an agent brief and a folder of documents, verifies the requested scope, then builds, evaluates, and repairs a runnable agent. Each build saves the evidence behind its result, including the cases the retained agent still fails.

[Walkthrough script and captions](https://github.com/Adityabit102/forgeai-workbench/releases/tag/v1.0.0) · [Delivery checklist](docs/PLAN.md) · [Architecture and verification](docs/VERIFICATION.md)

## Run locally

Use Python 3.11 or newer, [uv](https://docs.astral.sh/uv/getting-started/installation/), [Ollama](https://ollama.com/), and Node.js 22.12 or newer for the web UI. Start Ollama, then run these from the repository root.

```sh
ollama pull qwen2.5:3b
uv sync --locked --extra dev
(cd frontend && npm ci && npm run build)
uv run forgeai serve
```

Open [the workbench](http://127.0.0.1:8000/). The archive opens the two recorded runs immediately. Select a sample brief to run it again or upload your own text-based PDF, CSV, Markdown, or TXT files. The runtime and documents stay local. The optional weather tool contacts Open-Meteo only for an explicitly requested coordinate lookup.

### Access-controlled review hosting

For an online review, put an HTTPS reverse proxy or tunnel in front of the loopback app. Set `FORGE_REVIEW_PASSWORD` to a strong private password and share it only with reviewers. The browser sign-in user is `reviewer`. Use a separate `FORGE_RUNS` directory for uploaded review documents. Set `FORGE_REVIEW_SESSION_KEY` to a separate random secret if sessions should survive app restarts. Keep both secrets in the host environment.

For cloud review hosting, use [Hugging Face with Groq](docs/HUGGINGFACE.md), [Northflank with Groq](docs/NORTHFLANK.md), or [Oracle Always Free with Ollama](docs/HOSTING.md).

Each authenticated browser has its own run history. The two fictional demonstrations are pinned in the workbench, with direct links to their run reports and agents. The Hugging Face edition uses the bundled [Groq run records](demos/groq), which are restored from the deployment package after a restart. A local review tunnel needs the app, Ollama, and the tunnel process running for the link to work. [Cloudflare Quick Tunnels](https://developers.cloudflare.com/tunnel/get-started/quick-tunnels/)

### Unattended build and chat

```sh
uv run forgeai build \
  --brief-file demos/shore-people/brief.txt \
  --docs demos/shore-people/docs \
  --out forge-runs/shore-rebuild

uv run forgeai chat \
  --agent forge-runs/shore-rebuild/agent.json \
  --docs demos/shore-people/docs
```

Use a fresh output directory for each build. For the reviewer’s own material, replace the brief and document paths. Add `--interview` for up to five clarification questions and an editable requirements checkpoint. Add `--iterations 0` for a baseline-only run, or set `--seconds` and `--tokens` to constrain the run. Use `--question "..."` and optionally `--json` for a single chat response.

Try these questions against the committed definitions.

| Agent | Example |
|---|---|
| Shore people | How many annual leave days do permanent shore staff get? |
| Shore people | What overseas relocation allowance can I claim? |
| Fleet spares | What is the quotation validity for standard Meridian spares? |
| Fleet spares | `/lookup MVR-204` |
| Fleet spares | `/calc 3 * 48` |

### Replay old evaluations after a source change

First rebuild with the changed documents. Then point `--agent` and `--docs` to the regenerated definition and its matching corpus.

```sh
uv run forgeai regress \
  --agent forge-runs/rebuilt/agent.json --docs path/to/changed-documents \
  --baseline demos/shore-people/run --out forge-runs/regression.json
```

The regression report carries the old assertions forward and identifies failed cases that previously passed, along with recoveries, cases lacking a prior result, and assertions that moved or disappeared from the sources.

## Recorded runs

Both runs used Ollama’s Qwen2.5 3B. Repair and holdout scores below count only completed rounds. The test suites have distinct questions within each run and share that run’s source corpus.

| Build | Baseline repair | Retained repair | Holdout | Remaining issue |
|---|---:|---:|---:|---|
| [Shore people policy](demos/shore-people/run/REPORT.md) | 15/19 | 19/19 | 7/7 | Overseas relocation allowance had no supporting document and was excluded at intake. |
| [Fleet spares desk](demos/fleet-spares/run/REPORT.md) | 15/18 | 17/18 | 7/7 | A vendor-return question assumes who obtains a return authorization. The source states the requirement and deadline. |

[Shore people artifacts](demos/shore-people/run) · [Fleet spares artifacts](demos/fleet-spares/run) · [Fictional source provenance](demos/SYNTHESIS.md) · [Generation prompts](forge/prompts)

Each run includes `requirements.json`, `agent.json`, `evaluations.json`, `scorecards.json`, `iteration-log.json`, `report.json`, and raw per-case traces and definition snapshots under `iterations/`.

## Verification

```sh
uv run --extra dev python -m pytest -q
uv run python -m compileall -q forge tests demos
(cd frontend && npm ci && npm run build)
```

With the workbench running, execute `npx playwright install chromium` followed by `npm test` from `frontend/`. Set `FORGE_E2E_LIVE=1` to also exercise real model chat and the upload/checkpoint/build flow. Set `FORGE_TEST_URL` to test a different local server. Browser tests create a run in the configured server workspace.

The model selects passage IDs. Python constructs every document answer from the immutable retrieved text. The judge checks response status, provenance, and required fact spans. It can expose missing facts and bad refusals, but exact span matches and a small held-out suite cannot establish semantic correctness on arbitrary questions.
