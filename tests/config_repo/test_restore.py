import subprocess

import yaml

from aios.config.app_config import AppConfig
from aios.config.settings import Settings
from aios.config_repo.config_repo_bootstrap import ConfigRepoBootstrap
from aios.config_repo.config_repo_initializer import ConfigRepoInitializer
from aios.entities.agents.agent import Agent
from aios.entities.users.permission import Permission
from aios.entities.users.role import Role
from tests.config_repo.repo_world import RepoWorld


def git(*args: str) -> str:
    return subprocess.run(["git", *args], capture_output=True, text=True, check=True).stdout


def _initializer(w: RepoWorld, tmp_path, collections=None):  # type: ignore[no-untyped-def]
    return ConfigRepoInitializer(
        w.store,
        w.legacy,
        collections or [*w.collections, w.roles],
        {},
        legacy_config=tmp_path / "data" / "config.yaml",
    )


async def test_a_new_repository_takes_config_yaml_in_its_first_commit(tmp_path) -> None:
    w = RepoWorld(tmp_path)
    (tmp_path / "data").mkdir()
    (tmp_path / "data" / "config.yaml").write_text("channels: [web]\n")
    await _initializer(w, tmp_path).run()
    assert (w.root / "aios.yaml").read_text() == "channels: [web]\n"
    assert not (tmp_path / "data" / "config.yaml").exists()
    assert (tmp_path / "data" / "config.yaml.moved-to-repository").exists()
    assert len(w.log(".")) == 1


async def test_roles_move_into_an_older_repository_once(tmp_path) -> None:
    w = RepoWorld(tmp_path)
    await _initializer(w, tmp_path, w.collections).run()  # an older version: no roles
    (w.root / ".aios-imported").unlink()  # older versions wrote no marker either
    git("-C", str(w.root), "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qam", "older")
    owner = Role(id="owner", name="Owner", permissions={Permission.ADMINISTER})
    await w.legacy.put("roles", "owner", owner.model_dump(mode="json"))
    await _initializer(w, tmp_path).run()
    assert w.roles.get("owner") == owner and (w.root / "roles" / "owner.yaml").exists()
    await w.roles.delete("owner")
    await _initializer(w, tmp_path).run()
    await w.roles.load()
    assert w.roles.get("owner") is None  # imported once, never again


async def test_a_new_machine_clones_its_whole_configuration(tmp_path, monkeypatch) -> None:
    old = RepoWorld(tmp_path / "old")
    (tmp_path / "old" / "data").mkdir(parents=True)
    (tmp_path / "old" / "data" / "config.yaml").write_text("channels: [slack, web]\n")
    await _initializer(old, tmp_path / "old").run()
    await old.agents.put(Agent(id="weather", description="Weather.", prompt="Say it.\n"))
    bare = tmp_path / "github.git"
    git("clone", "--quiet", "--bare", str(old.root), str(bare))

    new_data = tmp_path / "new"
    monkeypatch.setenv("AIOS_DATA_DIR", str(new_data))
    monkeypatch.setenv("AIOS_CONFIG_REMOTE", str(bare))
    settings = Settings()
    ConfigRepoBootstrap(settings).run()
    assert settings.resolved_config_file() == new_data / "config" / "aios.yaml"
    assert settings.resolved_config_file().read_text() == "channels: [slack, web]\n"
    assert (new_data / "config" / "agents" / "weather.md").exists()


async def test_a_new_machine_clones_into_a_configuration_root_of_its_own(
    tmp_path, monkeypatch
) -> None:
    old = RepoWorld(tmp_path / "old")
    await _initializer(old, tmp_path / "old").run()
    await old.agents.put(Agent(id="weather", description="Weather.", prompt="Say it.\n"))
    bare = tmp_path / "github.git"
    git("clone", "--quiet", "--bare", str(old.root), str(bare))

    monkeypatch.setenv("AIOS_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("AIOS_CONFIG_DIR", str(tmp_path / "config"))
    monkeypatch.setenv("AIOS_CONFIG_REMOTE", str(bare))
    ConfigRepoBootstrap(Settings()).run()
    assert (tmp_path / "config" / "agents" / "weather.md").exists()
    assert not (tmp_path / "data" / "config").exists()


async def test_an_existing_repository_gets_config_yaml_moved_in(tmp_path, monkeypatch) -> None:
    from aios.config_repo.current_author import AIOS
    from aios.config_repo.git_repository import GitRepository

    data = tmp_path / "data"
    repo = GitRepository(data / "config")
    repo.init()
    (repo.root / "x").write_text("x")
    repo.commit(["x"], "first", AIOS)
    (data / "config.yaml").write_text("channels: [web]\n")
    monkeypatch.setenv("AIOS_DATA_DIR", str(data))
    ConfigRepoBootstrap(Settings()).run()
    assert (repo.root / "aios.yaml").read_text() == "channels: [web]\n"
    assert "aios.yaml: moved in" in git("-C", str(repo.root), "log", "-1", "--format=%s")
    assert (data / "config.yaml.moved-to-repository").exists()


async def test_a_one_shot_deployment_brings_its_first_config_in_the_environment(
    tmp_path, monkeypatch
) -> None:
    data = tmp_path / "data"
    monkeypatch.setenv("AIOS_DATA_DIR", str(data))
    monkeypatch.setenv("AIOS_INITIAL_CONFIG", '{"channels": ["web"]}')
    ConfigRepoBootstrap(Settings()).run()
    assert (data / "config.yaml").read_text() == "channels:\n- web\n"


async def test_the_initial_config_never_replaces_one_that_is_there(tmp_path, monkeypatch) -> None:
    data = tmp_path / "data"
    data.mkdir()
    (data / "config.yaml").write_text("channels: [slack]\n")
    monkeypatch.setenv("AIOS_DATA_DIR", str(data))
    monkeypatch.setenv("AIOS_INITIAL_CONFIG", "channels: [web]")
    ConfigRepoBootstrap(Settings()).run()
    assert (data / "config.yaml").read_text() == "channels: [slack]\n"


async def test_the_initial_config_is_ignored_once_there_is_a_repository(
    tmp_path, monkeypatch
) -> None:
    from aios.config_repo.git_repository import GitRepository

    data = tmp_path / "data"
    GitRepository(data / "config").init()
    monkeypatch.setenv("AIOS_DATA_DIR", str(data))
    monkeypatch.setenv("AIOS_INITIAL_CONFIG", "channels: [web]")
    ConfigRepoBootstrap(Settings()).run()
    assert not (data / "config.yaml").exists()


async def test_a_committed_aios_yaml_missing_on_disk_is_put_back(tmp_path, monkeypatch) -> None:
    from aios.config_repo.current_author import AIOS
    from aios.config_repo.git_repository import GitRepository

    data = tmp_path / "data"
    repo = GitRepository(data / "config")
    repo.init()
    (repo.root / "aios.yaml").write_text("web:\n  auth:\n    mode: password\n")
    repo.commit(["aios.yaml"], "first", AIOS)
    monkeypatch.setenv("AIOS_DATA_DIR", str(data))
    (repo.root / "aios.yaml").unlink()
    ConfigRepoBootstrap(Settings()).run()
    assert (repo.root / "aios.yaml").read_text() == "web:\n  auth:\n    mode: password\n"
    (repo.root / "aios.yaml").write_text("\n")
    ConfigRepoBootstrap(Settings()).run()
    assert "password" in (repo.root / "aios.yaml").read_text()
    (repo.root / "aios.yaml").write_text("timezone: UTC\n")  # an edit in progress stays
    ConfigRepoBootstrap(Settings()).run()
    assert (repo.root / "aios.yaml").read_text() == "timezone: UTC\n"


def test_a_brand_new_data_dir_gets_the_password_login(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("AIOS_DATA_DIR", str(tmp_path / "data"))
    settings = Settings()
    ConfigRepoBootstrap(settings).run()
    text = settings.legacy_config_file().read_text()
    loaded = AppConfig.model_validate(yaml.safe_load(text))
    assert loaded.web.effective_auth().own_logins() == ["password"]
