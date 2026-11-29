"""Hugging Face Gradio entry point for the ForgeAI workbench."""

import os
import sys
import tempfile
from pathlib import Path
from zipfile import ZipFile

import gradio as gr
import uvicorn

space_root = Path(__file__).resolve().parent
runtime = tempfile.TemporaryDirectory(prefix="forgeai-space-")
source_root = Path(runtime.name)
with ZipFile(space_root / "forgeai.zip") as files:
    files.extractall(source_root)

sys.path.insert(0, str(source_root))
os.environ.setdefault("FORGE_PROVIDER", "groq")
os.environ.setdefault("FORGE_RUNS", str(source_root / "runs"))

from forge.server import DEMOS, app, details  # noqa: E402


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
        "Choose a fictional demo to see its coverage, evaluation scores, and remaining issues. "
        "[Open the full workbench](/) to build and chat on Groq."
    )
    sample = gr.Dropdown(choices=choices, value=choices[0][1], label="Recorded run")
    inspect = gr.Button("Inspect evaluation", variant="primary")
    report = gr.JSON(label="Evaluation evidence")
    inspect.click(inspect_demo, inputs=sample, outputs=report)

app = gr.mount_gradio_app(
    app, evidence, path="/gradio", show_error=False,
    blocked_paths=[str(source_root), str(space_root)], run_history=False,
)


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=int(os.getenv("PORT", "7860")))
