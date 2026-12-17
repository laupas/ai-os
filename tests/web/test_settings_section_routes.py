import yaml

from aios.config.ai_notice_config import DEFAULT_CHAT_TEXT, AiNoticeConfig
from tests.web.console import ALICE, BOB, Console

YAML = """\
channels: [web]
approval:
  always:          # asked every time
    - mcp__gcal__update-event
agent:
  auth: api_key
"""


async def test_sections_come_with_their_schema_and_what_is_set(tmp_path) -> None:
    async with Console(tmp_path) as c:
        c.config_file.write_text(YAML)
        data = await (await c.client.get("/api/settings/sections", headers=c.headers(ALICE))).json()
        sections = data["sections"]
        assert set(sections) == {
            "timezone",
            "language",
            "triggers",
            "agent",
            "approval",
            "permissions",
            "api_docs",
            "shell",
            "rate_limits",
            "store_updates",
            "aios_updates",
            "cleanup",
            "memory_consolidation",
            "knowledge",
            "storages",
            "ai_notice",
            "icons",
            "budgets",
        }
        assert data["collections"] == {"memories": "write"}
        assert sections["approval"]["value"] == {"always": ["mcp__gcal__update-event"]}
        assert sections["triggers"]["value"] is None
        assert sections["timezone"]["schema"]["default"] == "Europe/Zurich"
        assert "$defs" in sections["agent"]["schema"]


async def test_a_section_save_keeps_the_rest_and_its_comments(tmp_path) -> None:
    async with Console(tmp_path) as c:
        c.config_file.write_text(YAML)
        value = {"always": ["mcp__gcal__update-event"], "deny": ["mcp__gmail__send_email"]}
        response = await c.client.put(
            "/api/settings/sections/approval",
            json={"value": value},
            headers=c.headers(ALICE, write=True),
        )
        assert response.status == 200
        text = c.config_file.read_text()
        assert "# asked every time" in text
        assert yaml.safe_load(text) == {
            "channels": ["web"],
            "approval": value,
            "agent": {"auth": "api_key"},
        }


async def test_a_wrong_value_is_refused_with_a_readable_reason(tmp_path) -> None:
    async with Console(tmp_path) as c:
        c.config_file.write_text(YAML)
        h = c.headers(ALICE, write=True)
        bash = await c.client.put(
            "/api/settings/sections/agent",
            json={"value": {"auth": "api_key", "builtin_tools": ["Bash"]}},
            headers=h,
        )
        zone = await c.client.put(
            "/api/settings/sections/timezone", json={"value": "Mars/Base"}, headers=h
        )
        assert bash.status == 400 and "Bash is never given" in await bash.text()
        assert zone.status == 400 and "unknown timezone" in await zone.text()
        assert c.config_file.read_text() == YAML


async def test_web_and_other_sections_stay_on_the_yaml_tab(tmp_path) -> None:
    async with Console(tmp_path) as c:
        response = await c.client.put(
            "/api/settings/sections/web",
            json={"value": {"enabled": False}},
            headers=c.headers(ALICE, write=True),
        )
        assert response.status == 404


async def test_sections_are_for_administrators_only(tmp_path) -> None:
    async with Console(tmp_path) as c:
        response = await c.client.put(
            "/api/settings/sections/timezone",
            json={"value": "UTC"},
            headers=c.headers(BOB, write=True),
        )
        assert response.status == 403


async def test_agent_access_can_change_only_where_it_is_not_fixed(tmp_path) -> None:
    async with Console(tmp_path) as c:
        h = c.headers(ALICE, write=True)
        ok = await c.client.put(
            "/api/settings/sections/permissions",
            json={"value": {"data:memories": "read", "WebFetch": "ask"}},
            headers=h,
        )
        fixed = await c.client.put(
            "/api/settings/sections/permissions",
            json={"value": {"data:agents": "write"}},
            headers=h,
        )
        assert ok.status == 200 and fixed.status == 400
        assert "fixed for data:agents" in await fixed.text()
        assert yaml.safe_load(c.config_file.read_text())["permissions"] == {
            "data:memories": "read",
            "WebFetch": "ask",
        }
        wrong = await c.client.put(
            "/api/settings/sections/permissions",
            json={"value": {"data:memories": "allow"}},
            headers=h,
        )
        assert wrong.status == 400 and "not one of none, read, ask, write" in await wrong.text()


async def test_the_ai_notice_footer_is_saved_and_can_be_switched_off(tmp_path) -> None:
    async with Console(tmp_path) as c:
        c.config_file.write_text(YAML)
        for footer in ["KI-generiert für {user}", ""]:
            response = await c.client.put(
                "/api/settings/sections/ai_notice",
                json={"value": {"message_footer": footer}},
                headers=c.headers(ALICE, write=True),
            )
            assert response.status == 200
            saved = yaml.safe_load(c.config_file.read_text())
            assert saved["ai_notice"] == {"message_footer": footer}


async def test_the_chat_notice_can_be_switched_off(tmp_path) -> None:
    async with Console(tmp_path) as c:
        c.config_file.write_text(YAML)
        response = await c.client.put(
            "/api/settings/sections/ai_notice",
            json={"value": {"chat_notice": False}},
            headers=c.headers(ALICE, write=True),
        )
        assert response.status == 200
        assert yaml.safe_load(c.config_file.read_text())["ai_notice"] == {"chat_notice": False}


def test_the_chat_line_falls_back_to_the_default_and_is_none_when_off() -> None:
    assert AiNoticeConfig().chat_line() == DEFAULT_CHAT_TEXT
    assert AiNoticeConfig(chat_text="  ").chat_line() == DEFAULT_CHAT_TEXT
    assert AiNoticeConfig(chat_text="KI-Antworten prüfen.").chat_line() == "KI-Antworten prüfen."
    assert AiNoticeConfig(chat_notice=False, chat_text="x").chat_line() is None


async def test_icons_are_saved_and_previewed(tmp_path) -> None:
    async with Console(tmp_path) as c:
        c.config_file.write_text("channels:\n  web: {}\n  teams:\n    emoji: {partyparrot: 🦜}\n")
        c.live_config.apply(c.config_file.read_text())
        response = await c.client.put(
            "/api/settings/sections/icons",
            json={"value": {"workflow": "rocket", "done": ""}},
            headers=c.headers(ALICE, write=True),
        )
        assert response.status == 200
        saved = yaml.safe_load(c.config_file.read_text())["icons"]
        assert saved == {"workflow": "rocket", "done": ""}

        url = "/api/settings/emoji?names=sparkles,:robot_face:,partyparrot,nope,"
        shown = await (await c.client.get(url, headers=c.headers(ALICE))).json()
        assert shown == {
            "emoji": {"sparkles": "✨", "robot_face": "🤖", "partyparrot": "🦜", "nope": None}
        }
        assert (await c.client.get(url, headers=c.headers(BOB))).status == 403
