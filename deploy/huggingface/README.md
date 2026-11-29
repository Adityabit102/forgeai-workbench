---
title: ForgeAI Workbench
emoji: ⚓
colorFrom: blue
colorTo: green
sdk: gradio
sdk_version: 6.32.0
python_version: "3.12"
app_file: app.py
pinned: false
models:
  - sentence-transformers/all-MiniLM-L6-v2
preload_from_hub:
  - sentence-transformers/all-MiniLM-L6-v2 1_Pooling/config.json,config.json,config_sentence_transformers.json,model.safetensors,modules.json,sentence_bert_config.json,special_tokens_map.json,tokenizer.json,tokenizer_config.json,vocab.txt
---

ForgeAI builds and evaluates grounded document agents. The review workbench is
at the root of the app. The Gradio evidence viewer is available at `/gradio/`.

The live factory uses Groq. The bundled reports identify the model used to
produce each evaluation. The Gradio viewer uses ZeroGPU for semantic search
over the recorded evaluation cases.
