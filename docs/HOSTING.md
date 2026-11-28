# Oracle Always Free hosting

ForgeAI and Ollama run together on an Oracle Ampere A1 VM. Ollama uses the same Qwen2.5 3B model as the committed demonstrations. Uploads, run reports, model weights, and TLS certificates are stored in Docker volumes on the VM's boot disk.

## Provision the server

In the OCI account's home region, select the **Always Free eligible** `VM.Standard.A1.Flex` shape with Ubuntu ARM64, 2 OCPUs, 12 GB memory, and the default boot volume. Check that the account's existing A1 and storage usage leave room in the Always Free allowance. Oracle currently documents up to 2 A1 OCPUs, 12 GB RAM, and 200 GB total boot and block storage. Capacity varies by region, and idle instances may be reclaimed. [Always Free resources](https://docs.oracle.com/en-us/iaas/Content/FreeTier/freetier_topic-Always_Free_Resources.htm)

For Caddy HTTPS, use a public subnet and allow inbound TCP 80 and 443 in the OCI network rules. Restrict inbound SSH to the administrator's IP where practical. Leave ports 8000 and 11434 private. Install [Docker Engine with the Compose plugin](https://docs.docker.com/engine/install/ubuntu/) on the VM.

## Deploy

1. Copy the private repository checkout to the VM over SSH, or clone it using authenticated Git access. Keep repository visibility private.
2. Choose an existing hostname pointed to the VM's public IP. If you do not own a domain, an IP-derived `sslip.io` hostname can work without a domain purchase. For example, the documentation-only address `203.0.113.10` maps to `203-0-113-10.sslip.io`. Verify DNS before requesting the certificate. [sslip.io DNS](https://github.com/cunnie/sslip.io) · [Caddy HTTPS](https://caddyserver.com/docs/quick-starts/https)
3. In the checkout, create a private Compose environment file. Replace the example hostname with the chosen one.

```sh
umask 077
{
  printf 'FORGE_REVIEW_PASSWORD=%s\n' "$(openssl rand -hex 16)"
  printf 'FORGE_REVIEW_SESSION_KEY=%s\n' "$(openssl rand -hex 32)"
  printf 'FORGE_HOSTNAME=%s\n' 'your-review-host.example'
} > .env
docker compose --profile https up -d --build
```

The initial setup downloads the model. `docker compose ps -a` should show `model-setup` exited successfully and the other services running. Caddy provisions TLS automatically when the hostname resolves and ports 80 and 443 are reachable. For an existing HTTPS proxy or tunnel on the same host, omit `--profile https` and forward to `127.0.0.1:8000`.

## Verify reviewer access

Open the HTTPS URL and sign in as `reviewer` with the private password. Check that Ollama shows as connected. Open the shore demo in the sandbox and ask how many annual leave days permanent shore staff get. Then upload a small text document, run a build, and download the report ZIP. Share the password privately. A browser keeps access to its own run history through a session cookie.

Use `docker compose --profile https down` to stop the services and keep their data volumes. Start them again with the same `.env` to retain reviewer sessions. Back up the run volume before replacing the VM.
