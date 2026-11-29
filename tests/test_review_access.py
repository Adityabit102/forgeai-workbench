import asyncio
import json

import httpx

from forge import server


def test_hosted_access_and_run_ownership(monkeypatch, tmp_path):
    monkeypatch.setattr(server, "ROOT", tmp_path)
    monkeypatch.setattr(server, "REVIEW_PASSWORD", "test-password")
    asyncio.run(check_review_access(tmp_path))


async def check_review_access(tmp_path):
    auth = ("reviewer", "test-password")
    transport = httpx.ASGITransport(app=server.app)
    async with (
        httpx.AsyncClient(transport=transport, base_url="https://forge.test") as client,
        httpx.AsyncClient(transport=transport, base_url="https://forge.test") as other,
    ):
        unauthorized = await client.get("/api/runs")
        assert unauthorized.status_code == 401
        assert unauthorized.headers["WWW-Authenticate"].startswith("Basic")
        assert (await client.get("/api/runs", auth=("reviewer", "wrong"))).status_code == 401

        response = await client.get("/api/runs", auth=auth)
        assert response.status_code == 200
        cookie = response.headers["set-cookie"]
        assert "HttpOnly" in cookie and "Secure" in cookie
        assert response.headers["Cache-Control"] == "private, no-store"
        assert (await client.get("/api/runs/shore-people", auth=auth)).status_code == 200

        run_id = "a01234567890"
        folder = tmp_path / run_id
        folder.mkdir()
        (folder / "meta.json").write_text(json.dumps({
            "id": run_id, "title": "Private review", "state": "failed",
            "review_session": client.cookies[server.REVIEW_COOKIE].split(".")[0],
        }))

        assert run_id in [run["id"] for run in (await client.get("/api/runs", auth=auth)).json()]
        assert run_id not in [run["id"] for run in (await other.get("/api/runs", auth=auth)).json()]
        assert (await client.get(f"/api/runs/{run_id}", auth=auth)).status_code == 200
        assert (await other.get(f"/api/runs/{run_id}", auth=auth)).status_code == 404
        assert (await other.get(f"/api/runs/{run_id}/archive", auth=auth)).status_code == 404
        assert (await other.get(f"/api/runs/{run_id}/artifacts/agent.json", auth=auth)).status_code == 404
        assert (await other.post(f"/api/runs/{run_id}/chat", json={"question": "A test"}, auth=auth)).status_code == 404
        assert (await client.post("/api/runs", headers={"Origin": "https://elsewhere.test"}, auth=auth)).status_code == 403


def test_review_can_use_checksum_without_storing_password(monkeypatch):
    import base64
    import hashlib

    credential = base64.b64encode(b"reviewer:test-password").decode()
    monkeypatch.setattr(server, "REVIEW_PASSWORD", "")
    monkeypatch.setattr(server, "REVIEW_BASIC_SHA256", hashlib.sha256(credential.encode()).hexdigest())
    assert server.review_enabled()
    assert server.valid_review_credentials(f"Basic {credential}")
    assert not server.valid_review_credentials(f"Bearer {credential}")
    assert not server.valid_review_credentials("Basic unrelated")


def test_reviewer_autofill_requires_a_matching_opt_in(monkeypatch, tmp_path):
    (tmp_path / "index.html").write_text('<div id="root"></div>', encoding="utf-8")
    monkeypatch.setattr(server, "PUBLIC", tmp_path)
    monkeypatch.setattr(server, "REVIEW_BASIC_SHA256", "")
    monkeypatch.setattr(server, "REVIEW_PASSWORD", 'test-"password"')

    for value in ("", "incorrect"):
        monkeypatch.setattr(server, "REVIEW_AUTOFILL_PASSWORD", value)
        assert b"data-review-autofill" not in server.review_login_page().body

    monkeypatch.setattr(server, "REVIEW_AUTOFILL_PASSWORD", 'test-"password"')
    assert b'data-review-autofill="test-&quot;password&quot;"' in server.review_login_page().body
