import subprocess
from pathlib import Path

from aios.store.store_kind import StoreKind
from aios.store.store_ref import StoreRef
from tests.store.store_source_world import commit_change, make_source
from tests.web.console import ALICE, Console

NOTES_REF = StoreRef(kind=StoreKind.AGENT, id="notes")
NOTES = (
    "---\ndescription: Notes.\nmodel: haiku\npermissions: {}\n"
    "store: {title: Notes, version: '1.0.0'}\n---\n\n"
    "Keep notes.\nLine two.\nLine three.\nLine four.\nLine five.\n"
)


def _add_notes(root: Path) -> None:
    (root / "agents" / "notes.md").write_text(NOTES)
    git = ["git", "-C", str(root), "-c", "user.name=t", "-c", "user.email=t@example.com"]
    subprocess.run([*git, "add", "-A"], check=True)
    subprocess.run([*git, "commit", "-q", "-m", "notes"], check=True)


async def _installed(c: Console, tmp_path: Path) -> Path:
    """`notes` installed from a source; returns the source's folder."""
    root = tmp_path / "source"
    root.mkdir()
    url = make_source(root)
    _add_notes(root)
    h = c.headers(ALICE, write=True)
    assert (await c.client.post("/api/store/sources", json={"url": url}, headers=h)).status == 201
    body = {"source": url, "kind": "agent", "id": "notes"}
    assert (await c.client.post("/api/store/install", json=body, headers=h)).status == 200
    return root


async def _edit_here(c: Console, old: str, new: str) -> None:
    agents = c.agent_world.agents
    notes = agents.get("notes")
    assert notes is not None
    await agents.save(notes.model_copy(update={"prompt": notes.prompt.replace(old, new)}))


async def _new_version(c: Console, root: Path, old: str, new: str) -> None:
    commit_change(root, "agents/notes.md", "'1.0.0'", "'1.1.0'")
    commit_change(root, "agents/notes.md", old, new)
    await c.client.post("/api/store/refresh", headers=c.headers(ALICE, write=True))


async def _update(c: Console, **fields: object):  # type: ignore[no-untyped-def]
    body = {"kind": "agent", "id": "notes", **fields}
    return await c.client.post("/api/store/update", json=body, headers=c.headers(ALICE, write=True))


async def test_an_update_keeps_what_was_changed_here(tmp_path) -> None:
    async with Console(tmp_path) as c:
        root = await _installed(c, tmp_path)
        await _edit_here(c, "Keep notes.", "Keep short notes.")
        await _new_version(c, root, "Line five.", "Line five, better.")
        response = await _update(c)
        assert response.status == 200, await response.text()
        notes = c.agent_world.agents.get("notes")
        assert notes is not None
        assert "Keep short notes." in notes.prompt and "Line five, better." in notes.prompt
        # What it came as is the source's new version, not the merge.
        base = c.store_installer.installs.bases.get(NOTES_REF)
        assert base is not None and "Keep notes." in base["prompt"]
        assert "Line five, better." in base["prompt"]


async def test_the_same_lines_changed_on_both_sides_need_overwrite(tmp_path) -> None:
    async with Console(tmp_path) as c:
        root = await _installed(c, tmp_path)
        await _edit_here(c, "Line three.", "Line three, mine.")
        await _new_version(c, root, "Line three.", "Line three, theirs.")
        refused = await _update(c)
        assert refused.status == 409
        assert "prompt" in await refused.text()
        notes = c.agent_world.agents.get("notes")
        assert notes is not None and "Line three, mine." in notes.prompt
        assert c.store_installer.installs.get(NOTES_REF).version == "1.0.0"  # type: ignore[union-attr]
        taken = await _update(c, overwrite=True)
        assert taken.status == 200, await taken.text()
        notes = c.agent_world.agents.get("notes")
        assert notes is not None and "Line three, theirs." in notes.prompt


async def test_uninstalling_forgets_what_it_came_as(tmp_path) -> None:
    async with Console(tmp_path) as c:
        await _installed(c, tmp_path)
        assert c.store_installer.installs.bases.get(NOTES_REF) is not None
        body = {"kind": "agent", "id": "notes"}
        h = c.headers(ALICE, write=True)
        assert (await c.client.post("/api/store/uninstall", json=body, headers=h)).status == 200
        assert c.store_installer.installs.bases.get(NOTES_REF) is None
