import json

import yaml

from aios.config_repo.current_author import AIOS
from aios.entities.users.group import Group
from aios.entities.users.permission import Permission
from aios.users.permission_names_migration import PermissionNamesMigration
from tests.config_repo.repo_world import RepoWorld
from tests.web.console import ALICE, BOB, Console
from tests.web.test_knowledge_routes import COLLECTION, storage


def text(data: dict) -> dict:
    return {"text": json.dumps(data)}


def test_administer_brings_approve_but_not_how_ai_os_treats_someone() -> None:
    implied = Permission.ADMINISTER.implied
    assert Permission.APPROVE in implied and Permission.MANAGE_PEOPLE in implied
    assert Permission.CHAT not in implied and Permission.TRUSTED_RECIPIENT not in implied


def test_the_old_names_still_read() -> None:
    group = Group(
        id="g", name="G", permissions=["receive_unapproved", "manage_users", "manage_variables"]
    )
    assert group.permissions == {
        Permission.TRUSTED_RECIPIENT,
        Permission.MANAGE_PEOPLE,
        Permission.MANAGE_CONNECTORS,
    }


async def test_groups_are_written_back_with_the_new_names_once(tmp_path) -> None:
    w = RepoWorld(tmp_path)
    w.repo.init()
    (w.root / "groups").mkdir()
    (w.root / "groups" / "owner.yaml").write_text(
        "name: Owner\npermissions:\n- administer\n- manage_users\n- receive_unapproved\n"
    )
    (w.root / "groups" / "member.yaml").write_text("name: Member\npermissions:\n- chat\n")
    w.repo.commit(["groups"], "before", AIOS)
    groups = w._collection("groups", Group)  # type: ignore[attr-defined]
    await groups.load()
    member_log = len(w.repo.log("groups/member.yaml"))

    await PermissionNamesMigration(w.store, groups).run()
    await PermissionNamesMigration(w.store, groups).run()

    owner = yaml.safe_load((w.root / "groups" / "owner.yaml").read_text())
    assert sorted(owner["permissions"]) == ["administer", "manage_people", "trusted_recipient"]
    assert len(w.repo.log("groups/owner.yaml")) == 2  # "before" and one more
    assert len(w.repo.log("groups/member.yaml")) == member_log  # untouched
    assert w.repo.is_clean()


async def test_a_people_manager_manages_everyone_but_the_powerful(tmp_path) -> None:
    async with Console(tmp_path) as c:
        await c.grant("member", Permission.MANAGE_PEOPLE)
        bob = c.headers(BOB, write=True)
        # Bob's own group grants a powerful right now, so a second, plain group is his to manage.
        made = await c.client.post(
            "/api/settings/groups",
            json=text({"name": "Family", "permissions": ["chat"]}),
            headers=bob,
        )
        assert made.status == 201
        powerful = await c.client.post(
            "/api/settings/groups",
            json=text({"name": "Admins", "permissions": ["administer"]}),
            headers=bob,
        )
        assert powerful.status == 403
        settings = await (await c.client.get("/api/settings", headers=bob)).json()
        assert settings["config"] == "" and "family" in [g["id"] for g in settings["groups"]]

        carol = await c.client.post(
            "/api/settings/users",
            json=text({"name": "Carol", "group_ids": ["family"]}),
            headers=bob,
        )
        assert carol.status == 201
        carol_id = (await carol.json())["id"]
        into_owner = await c.client.put(
            f"/api/settings/users/{carol_id}",
            json=text({"name": "Carol", "group_ids": ["owner"]}),
            headers=bob,
        )
        assert into_owner.status == 403
        alice = c.world.users.get(c.world.alice.id)
        assert alice is not None
        renamed = await c.client.put(
            f"/api/settings/users/{alice.id}",
            json=text({**alice.model_dump(mode="json"), "name": "Al"}),
            headers=bob,
        )
        assert renamed.status == 403
        assert (await c.client.delete(f"/api/settings/users/{alice.id}", headers=bob)).status == 403
        assert (await c.client.delete("/api/settings/groups/owner", headers=bob)).status == 403
        assert (
            await c.client.put("/api/settings/config", json={"text": ""}, headers=bob)
        ).status == 403


async def test_who_is_in_a_team_needs_manage_teams(tmp_path) -> None:
    async with Console(tmp_path) as c:
        await c.grant("member", Permission.MANAGE_PEOPLE)
        bob = c.headers(BOB, write=True)
        assert (
            await c.client.post(
                "/api/teams", json={"name": "Garden", "member_ids": []}, headers=bob
            )
        ).status == 403
        await c.grant("member", Permission.MANAGE_TEAMS)
        team = await c.client.post(
            "/api/teams", json={"name": "Garden", "member_ids": []}, headers=bob
        )
        assert team.status == 201
        await c.world.groups.put(
            c.world.groups.get("member").model_copy(  # type: ignore[union-attr]
                update={"permissions": {Permission.CHAT, Permission.MANAGE_PEOPLE}}
            )
        )
        dana = await c.client.post(
            "/api/settings/users", json=text({"name": "Dana", "team_ids": ["garden"]}), headers=bob
        )
        assert dana.status == 403


async def test_view_usage_shows_everyone_s(tmp_path) -> None:
    async with Console(tmp_path) as c:
        mine = await (
            await c.client.get("/api/usage?from=2026-12-01&to=2026-12-02", headers=c.headers(BOB))
        ).json()
        assert mine["everyone"] is False
        await c.grant("member", Permission.VIEW_USAGE)
        all_of_it = await (
            await c.client.get("/api/usage?from=2026-12-01&to=2026-12-02", headers=c.headers(BOB))
        ).json()
        assert all_of_it["everyone"] is True
        assert (
            await c.client.delete("/api/usage", headers=c.headers(BOB, write=True))
        ).status == 403


async def test_a_knowledge_manager_uses_only_storages_they_may_read(tmp_path) -> None:
    async with Console(tmp_path) as c:
        await storage(c)
        await storage(c, name="hr", title="HR", available_to=[])
        bob = c.headers(BOB, write=True)
        assert (await c.client.get("/api/knowledge", headers=bob)).status == 403
        await c.grant("member", Permission.MANAGE_KNOWLEDGE)
        made = await c.client.post("/api/knowledge", json=COLLECTION, headers=bob)
        assert made.status == 201, await made.text()
        hidden = {
            **COLLECTION,
            "name": "hr",
            "available_to": [],
            "sources": [{"type": "storage", "storage": "hr"}],
        }
        assert (await c.client.post("/api/knowledge", json=hidden, headers=bob)).status == 403
        folder = {**COLLECTION, "name": "disk", "sources": [{"type": "path", "path": "/data"}]}
        assert (await c.client.post("/api/knowledge", json=folder, headers=bob)).status == 403
        admin = c.headers(ALICE, write=True)
        assert (await c.client.post("/api/knowledge", json=hidden, headers=admin)).status == 201
        listed = await (await c.client.get("/api/knowledge", headers=bob)).json()
        assert [r["name"] for r in listed["collections"]] == ["sops"]
        assert [s["id"] for s in listed["storages"]] == ["sops"]
        assert listed["folders"] is False
        assert (await c.client.get("/api/knowledge/hr/search?q=x", headers=bob)).status == 404
        assert (await c.client.delete("/api/knowledge/hr", headers=bob)).status == 404
