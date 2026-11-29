# Private Hugging Face review Space

ForgeAI can run on a private Gradio Space with ZeroGPU Free where the account is eligible. Gradio mounts an evaluation viewer at `/gradio/`. The original workbench and its build, chat, and artifact routes run at the Space root and use Groq for model inference. ZeroGPU is used when a visitor searches the recorded evaluation cases in the Gradio viewer.

Set `GROQ_API_KEY` and either `FORGE_REVIEW_PASSWORD` or `FORGE_REVIEW_BASIC_SHA256` as private Space secrets. An optional `FORGE_REVIEW_SESSION_KEY` keeps reviewer session signatures stable across process restarts. Open the Space's App tab while signed in to an authorized Hugging Face account, then sign in to ForgeAI as `reviewer`. Hugging Face returns 404 for direct `hf.space` links to private Spaces when the request lacks Space authorization.

Build and package the Space from the repository root.

```sh
(cd frontend && npm ci && npm run build)
python3 deploy/huggingface/pack.py /tmp/forgeai-space
```

Upload the four resulting files to the Space root. The package includes the built frontend, factory code, and fictional demo artifacts. Space container storage is temporary, so export the ZIP for any run that needs to survive a rebuild.

[Hugging Face Spaces and privacy](https://huggingface.co/docs/hub/spaces-overview) · [Gradio mounting](https://gradio.app/docs/gradio/mount_gradio_app) · [Groq data controls](https://console.groq.com/docs/your-data)
