# Northflank and Groq review hosting

The free cloud configuration uses a Northflank Developer Sandbox combined service and a Groq Free API key. Existing local builds use Ollama by default. Keep provider names visible when comparing exported evaluations. The review build sends prompts and selected source excerpts to Groq. [Northflank Sandbox](https://northflank.com/pricing) · [Groq Free limits](https://console.groq.com/docs/rate-limits) · [Groq data controls](https://console.groq.com/docs/your-data)

## Create the service

1. Link only the private ForgeAI repository to the Northflank team. In a Developer Sandbox project, create a **Combined service** from the repository's `main` branch and its root `Dockerfile`.
2. Use one Sandbox compute instance. Expose port **8000** over HTTP with Northflank's public HTTPS route. Use a TCP health check on 8000 if needed.
3. Add these runtime variables under **Environment variables**. Secret values belong in the platform's secret store.

| Variable | Setting |
|---|---|
| `FORGE_PROVIDER` | `groq` |
| `FORGE_MODEL` | `openai/gpt-oss-20b` |
| `GROQ_API_KEY` | An API key from the Groq Free project |
| `FORGE_REVIEW_PASSWORD` | A strong generated reviewer password |
| `FORGE_REVIEW_SESSION_KEY` | A separate random signing secret |

The app also accepts `FORGE_REVIEW_BASIC_SHA256` in place of the plaintext password. Set it to the SHA-256 hex digest of the standard Base64 encoding of `reviewer:<password>`. Use a random password. Reviewers sign in as `reviewer` with the original password.

[Northflank Dockerfile deployment](https://northflank.com/docs/v1/application/getting-started/build-and-deploy-your-code) · [Groq structured outputs](https://console.groq.com/docs/structured-outputs)

## Review and export

Open the public HTTPS URL and authenticate as `reviewer`. Verify that the workbench shows **Groq connected**, load a fictional brief, start a build, check a sourced chat answer, then export the ZIP. Groq rate limits can slow scoring.

The cloud service uses local container storage by default. Export any run that needs to survive a restart or redeploy. The original Ollama reports remain downloadable. To chat on Groq, rebuild from the same sample source documents or deploy separately generated Groq artifacts under `demos/groq/<sample>/run`.

For local provider-specific testing, export `GROQ_API_KEY` outside source control and run:

```sh
uv run forgeai build --provider groq \
  --brief-file demos/shore-people/brief.txt \
  --docs demos/shore-people/docs --out forge-runs/shore-groq
```
