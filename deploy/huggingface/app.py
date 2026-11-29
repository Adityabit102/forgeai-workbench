"""Hugging Face Gradio entry point for the ForgeAI workbench."""

import os
import sys
import tempfile
from functools import lru_cache
from pathlib import Path
from zipfile import ZipFile

import gradio as gr
import spaces
import uvicorn
from sentence_transformers import SentenceTransformer

space_root = Path(__file__).resolve().parent
runtime = tempfile.TemporaryDirectory(prefix="forgeai-space-")
source_root = Path(runtime.name)
with ZipFile(space_root / "forgeai.zip") as files:
    files.extractall(source_root)

sys.path.insert(0, str(source_root))
os.environ.setdefault("FORGE_PROVIDER", "groq")
os.environ.setdefault("FORGE_RUNS", str(source_root / "runs"))
os.environ.setdefault("FORGE_REVIEW_FORM_LOGIN", "1")
os.environ.setdefault("FORGE_EVIDENCE_VIEWER", "1")

from forge.server import DEMOS, app, details  # noqa: E402

EMBEDDING_MODEL = "sentence-transformers/all-MiniLM-L6-v2"
ZERO_GPU = os.getenv("ACCELERATOR") == "zero"


@lru_cache(maxsize=1)
def evidence_encoder() -> SentenceTransformer:
    return SentenceTransformer(EMBEDDING_MODEL, device="cuda" if ZERO_GPU else "cpu")


if ZERO_GPU:
    # ZeroGPU registers model tensors at startup and assigns a device on request.
    evidence_encoder()


@spaces.GPU(duration=15)
def search_evidence(run_id: str, query: str) -> list[dict]:
    if run_id not in DEMOS or not query.strip() or len(query) > 500:
        raise gr.Error("Choose a recorded run and enter a search of up to 500 characters.")
    rows = details(run_id)["cases"]
    passages = [" ".join([row["case"]["question"], *(fact["quote"] for fact in row["case"]["facts"])])
                for row in rows]
    vectors = evidence_encoder().encode([query, *passages], normalize_embeddings=True, convert_to_tensor=True)
    scores = (vectors[1:] @ vectors[0]).tolist()
    ranked = sorted(zip(scores, rows), key=lambda item: item[0], reverse=True)[:5]
    return [{"case": row["case"]["id"], "question": row["case"]["question"],
             "passed": (row["result"] or {}).get("passed"), "sources": row["case"]["facts"]}
            for _, row in ranked]


def inspect_demo(run_id: str) -> dict:
    if run_id not in DEMOS:
        raise gr.Error("Choose a recorded demo.")
    record = details(run_id)
    definition = record["definition"] or {}
    return {
        "model": definition.get("model"),
        "provider": definition.get("provider", "ollama"),
        "requirements": record["requirements"],
        "repair_scores": record["scorecards"],
        "remaining_issues": (record["report"] or {}).get("remaining", []),
    }


choices = [(demo["title"], key) for key, demo in DEMOS.items()]
with gr.Blocks(title="ForgeAI evidence viewer") as evidence:
    gr.Markdown(
        "# Inspect a recorded ForgeAI run\n\n"
        "Choose a fictional demo to see its coverage, evaluation scores, and remaining issues."
    )
    gr.HTML('<p><a href="/" target="_self">Open the full workbench</a> to build and chat on Groq.</p>')
    sample = gr.Dropdown(choices=choices, value=choices[0][1], label="Recorded run")
    inspect = gr.Button("Inspect evaluation", variant="primary")
    report = gr.JSON(label="Evaluation evidence")
    inspect.click(inspect_demo, inputs=sample, outputs=report)
    query = gr.Textbox(label="Find recorded test cases", placeholder="Try remote work or supplier returns")
    search = gr.Button("Find matching cases")
    matches = gr.JSON(label="Matching test cases and citations")
    search.click(search_evidence, inputs=[sample, query], outputs=matches)
    query.submit(search_evidence, inputs=[sample, query], outputs=matches)

app = gr.mount_gradio_app(
    app, evidence, path="/gradio", show_error=False, ssr_mode=False,
    blocked_paths=[str(source_root), str(space_root)], run_history=False, footer_links=[],
    css="""
      .gradio-container { background: #edece2 !important; color: #113343 !important; }
      .gradio-container .prose h1 { color: #033f63; letter-spacing: -.035em; }
      .gradio-container button.primary { background: #033f63; color: #fff; border: 1px solid #033f63; }
      .gradio-container .form, .gradio-container button { border-radius: 2px; }
    """,
)


if __name__ == "__main__":
    port_variable = "GRADIO_SERVER_PORT" if "SPACE_ID" in os.environ else "PORT"
    port = int(os.getenv(port_variable, "7860"))
    # Hugging Face signs private iframe URLs. Do not record their query strings.
    uvicorn.run(app, host="0.0.0.0", port=port, access_log=False)
