from datetime import UTC, datetime

from aios.agents.repo_agent_reader import RepoAgentReader
from aios.agents.repo_skill_reader import RepoSkillReader
from aios.config_repo.config_repo_initializer import ConfigRepoInitializer
from aios.config_repo.git_document_store import GitDocumentStore
from aios.config_repo.git_repository import GitRepository
from aios.config_repo.yaml_layout import YamlLayout
from aios.entities.runners.host_access import HostAccess
from aios.entities.runners.runner import Runner
from aios.storage.collection import Collection
from aios.storage.collection_definition import CollectionDefinition
from aios.storage.json_file_document_store import JsonFileDocumentStore

JOINED = ["token_sha256", "public_key", "join_sha256", "join_expires_at", "joined_at"]


def _runners(tmp_path) -> tuple[Collection[Runner], GitDocumentStore, JsonFileDocumentStore]:  # type: ignore[no-untyped-def]
    data = JsonFileDocumentStore(tmp_path / "data")
    store = GitDocumentStore(
        GitRepository(tmp_path / "config"),
        {"runners": YamlLayout("runners")},
        data,
        {"runners": JOINED},
    )
    collection = Collection(CollectionDefinition(name="runners", entity=Runner), store)
    return collection, store, data


async def test_a_runner_s_settings_are_a_file_and_what_joining_sets_stays_out(tmp_path) -> None:
    runners, store, data = _runners(tmp_path)
    store.repo.init()
    runner = Runner(
        id="mac",
        labels=["mac"],
        max_host_access=HostAccess.FILES,
        read_roots=["/Users/x/Documents"],
        overflow=True,
        token_sha256="a" * 64,
        public_key="key",
        joined_at=datetime(2026, 12, 13, tzinfo=UTC),
    )
    await runners.put(runner)
    text = (tmp_path / "config" / "runners" / "mac.yaml").read_text()
    assert "overflow: true" in text and "/Users/x/Documents" in text
    assert not any(field in text for field in JOINED)
    assert (await data.get("runners-state", "mac") or {})["token_sha256"] == "a" * 64

    await runners.put(runner.model_copy(update={"public_key": "other"}))  # joined again
    assert len(store.repo.log("runners/mac.yaml")) == 1  # no commit for that

    await runners.load()
    assert runners.get("mac") == runner.model_copy(update={"public_key": "other"})


async def test_a_token_hash_written_into_the_file_is_not_believed(tmp_path) -> None:
    runners, store, _ = _runners(tmp_path)
    store.repo.init()
    (tmp_path / "config" / "runners").mkdir(parents=True)
    (tmp_path / "config" / "runners" / "mac.yaml").write_text(
        f"labels: [mac]\ntoken_sha256: {'b' * 64}\npublic_key: mine\n"
    )
    store.repo.commit(["runners/mac.yaml"], "by hand", _Author())
    await runners.load()
    mac = runners.get("mac")
    assert mac is not None and mac.labels == ["mac"]
    assert mac.token_sha256 is None and mac.public_key is None  # never joined here


async def test_the_runners_of_the_data_dir_move_into_the_repository_once(tmp_path) -> None:
    runners, store, data = _runners(tmp_path)
    store.repo.init()
    store.repo.commit([], "empty", _Author())
    (tmp_path / "config" / ".aios-imported").write_text("agents\nskills\nconnectors\ntriggers\n")
    store.repo.commit([".aios-imported"], "marker", _Author())
    old = Runner(id="test", labels=["test"], token_sha256="c" * 64, public_key="k")
    await data.put("runners", "test", old.model_dump(mode="json"))
    (tmp_path / "agents").mkdir()
    (tmp_path / "skills").mkdir()
    initializer = ConfigRepoInitializer(
        store,
        data,
        [runners],
        RepoAgentReader(tmp_path / "agents"),
        RepoSkillReader(tmp_path / "skills"),
        {},
    )
    await initializer.run()
    assert runners.get("test") == old  # joined as before: it need not join again
    assert "token_sha256" not in (tmp_path / "config" / "runners" / "test.yaml").read_text()
    assert store.repo.log("runners/test.yaml")[0]["subject"] == "Imported runners"


class _Author:
    name = "t"
    email = "t@t"
