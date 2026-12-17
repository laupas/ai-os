import os

import pytest

from aios.backup.backup_roots import BackupRoots
from aios.disk.folder_explorer import FolderExplorer


def _write(root, files):  # type: ignore[no-untyped-def]
    for name, size in files.items():
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_bytes(b"x" * size)


def _explorer(tmp_path) -> FolderExplorer:  # type: ignore[no-untyped-def]
    roots = BackupRoots(tmp_path / "data", tmp_path / "config", tmp_path / "storages")
    _write(roots.data, {"users/a.json": 10, "users/b.json": 20, "logs/aios.log": 100})
    _write(roots.config, {"aios.yaml": 5})
    _write(roots.storages, {"qms/files/SOP.md": 1000})
    return FolderExplorer(roots)


def test_the_three_roots_with_their_sizes(tmp_path) -> None:
    roots = {r.name: r for r in _explorer(tmp_path).roots()}
    assert (roots["data"].size, roots["data"].files) == (130, 3)
    assert roots["config"].size == 5 and roots["storages"].size == 1000
    assert roots["storages"].inside is None and roots["data"].disk_total > 0


def test_a_config_inside_the_data_dir_says_so(tmp_path) -> None:
    _write(tmp_path, {"config/aios.yaml": 5})
    roots = {r.name: r for r in FolderExplorer(BackupRoots.single(tmp_path)).roots()}
    assert roots["config"].inside == "data" and roots["data"].size == 5


def test_a_folder_lists_its_entries_largest_first_with_sizes(tmp_path) -> None:
    explorer = _explorer(tmp_path)
    listing = explorer.listing("data")
    assert [(e.name, e.kind, e.size, e.files) for e in listing.entries] == [
        ("logs", "folder", 100, 1),
        ("users", "folder", 30, 2),
    ]
    users = explorer.listing("data", "users/")
    assert users.path == "users" and [e.name for e in users.entries] == ["b.json", "a.json"]
    assert explorer.listing("storages", "qms").size == 1000


def test_a_link_is_shown_and_never_followed(tmp_path) -> None:
    explorer = _explorer(tmp_path)
    os.symlink(tmp_path / "storages", tmp_path / "data" / "elsewhere")
    listing = explorer.listing("data")
    link = next(e for e in listing.entries if e.name == "elsewhere")
    assert link.kind == "link" and link.size == 0 and listing.size == 130
    with pytest.raises(ValueError):
        explorer.listing("data", "elsewhere/qms")


@pytest.mark.parametrize("path", ["../config", "users/../../config", "/etc"])
def test_a_path_cannot_leave_its_root(tmp_path, path) -> None:
    with pytest.raises((ValueError, FileNotFoundError)):
        _explorer(tmp_path).listing("data", path)


def test_an_unknown_root_or_folder_is_refused(tmp_path) -> None:
    explorer = _explorer(tmp_path)
    with pytest.raises(KeyError):
        explorer.listing("home")
    with pytest.raises(FileNotFoundError):
        explorer.listing("data", "users/a.json")
