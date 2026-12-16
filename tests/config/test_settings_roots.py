from pathlib import Path

import pytest
from pydantic import ValidationError

from aios.approvals.file_root_guard import FileRootGuard
from aios.config.settings import Settings


def _settings(monkeypatch, **env: str) -> Settings:  # type: ignore[no-untyped-def]
    for name in ("AIOS_CONFIG_DIR", "AIOS_STORAGES_DIR"):
        monkeypatch.delenv(name, raising=False)
    for name, value in env.items():
        monkeypatch.setenv(name, value)
    return Settings()


def test_without_their_own_roots_config_and_storages_stay_in_the_data_dir(
    tmp_path, monkeypatch
) -> None:
    settings = _settings(monkeypatch, AIOS_DATA_DIR=str(tmp_path / "data"))
    assert settings.config_dir() == tmp_path / "data" / "config"
    assert settings.storages_dir() == tmp_path / "data" / "storages"


def test_config_and_storages_can_each_have_a_root_of_their_own(tmp_path, monkeypatch) -> None:
    settings = _settings(
        monkeypatch,
        AIOS_DATA_DIR=str(tmp_path / "data"),
        AIOS_CONFIG_DIR=str(tmp_path / "config"),
        AIOS_STORAGES_DIR=str(tmp_path / "big-disk" / "storages"),
    )
    assert settings.config_dir() == tmp_path / "config"
    assert settings.storages_dir() == tmp_path / "big-disk" / "storages"
    assert settings.resolved_config_file() == tmp_path / "data" / "config.yaml"  # no repo yet
    (tmp_path / "config").mkdir()
    (tmp_path / "config" / "aios.yaml").write_text("channels: [web]\n")
    assert settings.resolved_config_file() == tmp_path / "config" / "aios.yaml"


@pytest.mark.parametrize(
    "env",
    [
        {"AIOS_CONFIG_DIR": "relative/config"},
        {"AIOS_CONFIG_DIR": "{data}/config"},  # the same as without it, but said twice
        {"AIOS_STORAGES_DIR": "{data}/inside"},
        {"AIOS_STORAGES_DIR": "{tmp}"},  # around the data dir
        {"AIOS_CONFIG_DIR": "{tmp}/one", "AIOS_STORAGES_DIR": "{tmp}/one/two"},
    ],
)
def test_roots_that_overlap_or_are_relative_are_refused(tmp_path, monkeypatch, env) -> None:
    data = tmp_path / "data"
    filled = {k: v.format(data=data, tmp=tmp_path) for k, v in env.items()}
    with pytest.raises(ValidationError):
        _settings(monkeypatch, AIOS_DATA_DIR=str(data), **filled)


def test_a_root_inside_ai_os_code_is_refused(tmp_path, monkeypatch) -> None:
    with pytest.raises(ValidationError, match="code"):
        _settings(
            monkeypatch,
            AIOS_DATA_DIR=str(tmp_path / "data"),
            AIOS_REPO_DIR=str(tmp_path / "app"),
            AIOS_STORAGES_DIR=str(tmp_path / "app" / "storages"),
        )


def test_agents_reach_none_of_the_three_roots(tmp_path, monkeypatch) -> None:
    settings = _settings(
        monkeypatch,
        AIOS_DATA_DIR=str(tmp_path / "data"),
        AIOS_CONFIG_DIR=str(tmp_path / "config"),
        AIOS_STORAGES_DIR=str(tmp_path / "storages"),
    )
    guard = FileRootGuard(settings.protected_dirs())
    for root in ("data", "config", "storages", "storages/qms/files"):
        assert guard.problem(str(tmp_path / root)) is not None, root
    assert "contains" in (guard.problem(str(tmp_path)) or "")
    assert guard.problem(str(tmp_path / "elsewhere")) is None
    assert Path.home() / ".claude" in settings.protected_dirs()
