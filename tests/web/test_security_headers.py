import base64
import hashlib

from tests.web.console import ALICE, Console


async def test_every_answer_carries_the_security_headers(tmp_path) -> None:
    async with Console(tmp_path) as c:
        for path in ("/", "/api/me", "/static/assets/index-abc123.js", "/api/nothing-here"):
            headers = (await c.client.get(path, headers=c.headers(ALICE))).headers
            assert "script-src 'self'" in headers["Content-Security-Policy"]
            assert "frame-ancestors 'none'" in headers["Content-Security-Policy"]
            assert headers["X-Frame-Options"] == "DENY"
            assert headers["X-Content-Type-Options"] == "nosniff"
            assert headers["Referrer-Policy"] == "same-origin"
            assert "microphone=(self)" in headers["Permissions-Policy"]


async def test_hsts_only_once_the_console_is_reached_over_https(tmp_path) -> None:
    async with Console(tmp_path) as c:
        plain = await c.client.get("/")
        assert "Strict-Transport-Security" not in plain.headers
        proxied = await c.client.get("/", headers={"X-Forwarded-Proto": "https"})
        assert proxied.headers["Strict-Transport-Security"].startswith("max-age=31536000")


async def test_the_api_docs_page_keeps_its_own_policy(tmp_path) -> None:
    async with Console(tmp_path) as c:
        await c.client.put(
            "/api/settings/sections/api_docs",
            json={"value": {"enabled": True}},
            headers=c.headers(ALICE, write=True),
        )
        page = await c.client.get("/api/docs", headers=c.headers(ALICE))
        policy = page.headers["Content-Security-Policy"]
        assert "https://cdn.jsdelivr.net" in policy
        assert page.headers["X-Frame-Options"] == "DENY"
        # The CDN's files are pinned, and only this page's own script runs inline.
        text = await page.text()
        assert text.count('integrity="sha384-') == 2
        script_src = policy.split("script-src ")[1].split(";")[0]
        assert "unsafe-inline" not in script_src
        inline = text.split("<script>")[1].split("</script>")[0]
        digest = base64.b64encode(hashlib.sha256(inline.encode()).digest()).decode()
        assert f"'sha256-{digest}'" in script_src
