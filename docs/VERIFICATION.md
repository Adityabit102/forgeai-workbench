# Architecture and verification

## Pipeline

```text
Brief + source folder
  -> Local interview -> evidence verification -> requirements or guarded scope
  -> Declarative definition -> source-derived evaluation cases
  -> Baseline -> classify failures -> targeted repair -> retain strict gains
  -> Holdout checks -> final report + portable definition -> chat runner
```

- **Ingestion and retrieval.** Text PDFs preserve page and section locations, CSV preserves row locations, and Markdown/TXT preserves section references. A SHA-256 corpus fingerprint binds a definition to its own source files. Retrieval uses an in-process BM25 index with configurable word windows and overlap. The critic can widen retrieval, diversify across files, and decompose compound questions.
- **Small-model boundary.** Pydantic validates the schema at every model boundary. The runtime passes retrieved chunks as data, accepts only selected passage IDs, and assembles reply text from those verified passages. Tool execution is permission-filtered and can never call arbitrary URLs, execute supplied code, or perform writes. PDF extraction does not run document scripts.
- **Evaluation.** The generator seeds question wording from selected source facts. Code pins expected document, location, and quote. Some questions are written by the local model and some are derived from templates. Additional templates probe refusal and ambiguity. The deterministic judge never reads candidate prompts and does not rank by verbosity or model identity.
- **Repair.** Each failed case has one category. Retrieval misses can widen and diversify context. Compound failures can enable per-clause retrieval. Unsupported selections, omissions, and incorrect refusals can add specific prompt instructions. The loop retains a candidate only if the repair score improves. The final holdout is outside that decision.
- **Budgets.** The model client meters Ollama’s actual input/output token counts and caps output against a conservative preflight estimate. Latency is measured against a monotonic deadline. If the limit ends a round, its partial trace is saved and omitted from completed scorecards.
- **Workbench.** React and TypeScript use the same FastAPI backend and Python engine as the CLI. Background jobs preserve run artifacts on disk. The local server binds to loopback and provides no multi-user authentication. Hosted deployments would need authentication, bounded storage, and a suitably sized Ollama service.
- **Design.** Indigo `#033f63`, ming `#28666e`, sage `#7c9885`, olive `#b5b682`, and gold `#fedc97` drive the interface and status colors. Sora titles, Manrope controls, and IBM Plex Mono labels separate navigation, data, and prose. The [ocean-current image](../frontend/src/ocean-current.webp) was generated with the built-in ImageGen tool using [this prompt](IMAGEGEN-PROMPT.md). Controls use native keyboard interactions with visible focus, and motion respects the reduced-motion preference.

## Review checks

| Check | Verified behavior |
|---|---|
| Intake and missing evidence | The HR fixture excludes relocation allowance and the separate media-lab fixture excludes equipment replacement waiver. |
| Agent tool isolation | HR attaches zero tools. Fleet spares attaches CSV lookup and calculator. The four-tool registry also includes current date and fixed-endpoint weather. |
| Evaluation generation | 26 unique cases for shore people and 25 for fleet spares. Both cover answerable, refusal, ambiguity, and cross-document questions and preserve source passages. |
| Repair and scoring | Each run saves baseline and changed definitions, classifies failures, logs edits and scores, and retains only strict gains. Both runs keep holdout questions out of repair. |
| Generic runtime | Browser and CLI executed the generated definitions. The browser also verified a cited lookup, a calculator result, and a refusal. |
| Clean checkout | An authenticated GitHub clone installed locked dependencies, compiled the Python and TypeScript code, and passed seven Python tests and four live Playwright tests. |
| Browser UI | Playwright checked validation, sample loading/removal, archive filters, case filters, evidence expansion, ZIP export, keyboard focus, mobile navigation, live chat, upload and checkpoint approval. |
| Media-lab build | An independent Markdown/TXT folder ran unattended. The repair split went 15/19 → 16/19, with 3/5 holdout. The remaining failures relate to recorder loans and walk-in reservations, which share the source collection but are outside the explicit lighting and returns topics. |
| Regression replay | Changing the annual leave entitlement from 22 to 24 working days and rebuilding made two previously passing assertions fail. Replay passed 24/26 and identified E02 and E14 as regressions. |
| Known limits | Extractive answers trade fluency for auditability. BM25 can miss synonyms. Light question validation can miss changes in agency or scope. Scanned PDFs require OCR. A corpus with one source cannot produce a genuine cross-document check. |

The public Ocean AI material establishes document retrieval and tool execution as relevant product patterns. It does not identify the organization’s internal framework choices. FastAPI, React/TypeScript, and a local structured-output model were selected for reproducibility. [MariApps OceanAI product details](https://www.mariapps.com/ocean-ai/) · [Ollama structured outputs](https://docs.ollama.com/capabilities/structured-outputs)
