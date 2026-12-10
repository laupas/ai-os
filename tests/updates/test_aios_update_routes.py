from aios.updates.latest_release import LatestRelease
from tests.web.console import ALICE, BOB, Console


async def test_an_administrator_sees_and_runs_the_check(tmp_path) -> None:
    async with Console(tmp_path) as c:
        c.aios_releases.release = LatestRelease(version="2.5.0", url="https://r")
        status = await (await c.client.get("/api/aios/updates", headers=c.headers(ALICE))).json()
        assert status["current"] == "2.4.0" and status["last"] is None
        assert status["enabled"] is True and status["repo"] == "laupas/ai-os"

        response = await c.client.post(
            "/api/aios/updates/check", headers=c.headers(ALICE, write=True)
        )
        status = await response.json()
        assert status["last"]["latest"] == "2.5.0" and status["last"]["newer"] is True
        assert "2.5.0 is available" in c.aios_notices.sent[0]


async def test_someone_who_is_not_an_administrator_gets_nothing(tmp_path) -> None:
    async with Console(tmp_path) as c:
        assert (await c.client.get("/api/aios/updates", headers=c.headers(BOB))).status == 403
        headers = c.headers(BOB, write=True)
        response = await c.client.post("/api/aios/updates/check", headers=headers)
        assert response.status == 403
        assert c.aios_releases.asked == []
