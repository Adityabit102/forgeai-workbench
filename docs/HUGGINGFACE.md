# Hugging Face review hosting

ForgeAI can run on a private Gradio Space with ZeroGPU Free where the account is eligible. Gradio mounts an evaluation viewer at `/gradio/`. The original workbench and its build, chat, and artifact routes run at the Space root and use Groq for model inference. ZeroGPU is used when a visitor searches the recorded evaluation cases in the Gradio viewer.

The public reviewer URL opens the ForgeAI sign-in directly. Its Space repository publishes the launcher and an encrypted runtime bundle. The assignment repository stays private. Set `GROQ_API_KEY`, `FORGE_DEPLOY_KEY`, and either `FORGE_REVIEW_PASSWORD` or `FORGE_REVIEW_BASIC_SHA256` as Space secrets. An optional `FORGE_REVIEW_SESSION_KEY` keeps reviewer sessions valid across process restarts. [Open the reviewer workbench](https://adityabit102-forgeai-review.hf.space/)

Set `FORGE_REVIEW_AUTOFILL_PASSWORD` to the matching shared reviewer password on the self-service Space. The login page makes that credential available to visitors through **Autofill reviewer credentials**.

Build and package the Space from the repository root.

```sh
(cd frontend && npm ci && npm run build)
python3 deploy/huggingface/pack.py /tmp/forgeai-space
```

Use the unencrypted bundle above for a private Space. For the public reviewer Space, build into a separate directory with `cryptography` installed and a file containing the URL-safe base64 deployment key configured as `FORGE_DEPLOY_KEY`.

```sh
python3 deploy/huggingface/pack.py /tmp/forgeai-review --key-file /secure/path/to/deployment-key
```

Upload the four resulting files to the public Space root. The package contains both recorded Groq runs, their reports, and their generated definitions. Reviewers can open them after a restart. Export the ZIP for newly created runs that need to survive a rebuild.

[Hugging Face Spaces and privacy](https://huggingface.co/docs/hub/spaces-overview) · [Gradio mounting](https://gradio.app/docs/gradio/mount_gradio_app) · [Groq data controls](https://console.groq.com/docs/your-data)
