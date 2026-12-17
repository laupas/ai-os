import os
import shutil
import stat
from datetime import UTC, datetime
from pathlib import Path, PurePosixPath

from aios.backup.backup_roots import BackupRoots
from aios.disk.disk_root import DiskRoot
from aios.disk.folder_entry import FolderEntry
from aios.disk.folder_listing import FolderListing


class FolderExplorer:
    """Looks into the data, config and storages folders for Settings → Folders: what
    is there and how large it is, never what a file says. Links are shown, never
    followed, and a path cannot leave its root."""

    def __init__(self, roots: BackupRoots) -> None:
        self._roots = {
            "data": Path(roots.data),
            "config": Path(roots.config),
            "storages": Path(roots.storages),
        }

    def roots(self) -> list[DiskRoot]:
        data = self._roots["data"]
        found: list[DiskRoot] = []
        for name, root in self._roots.items():
            size, files = self._measure(root)
            usage = shutil.disk_usage(root if root.is_dir() else data.parent)
            inside = "data" if name != "data" and root.is_relative_to(data) else None
            found.append(
                DiskRoot(
                    name=name,
                    location=str(root),
                    inside=inside,
                    size=size,
                    files=files,
                    disk_total=usage.total,
                    disk_free=usage.free,
                )
            )
        return found

    def listing(self, root: str, path: str = "") -> FolderListing:
        """Raises KeyError for an unknown root, ValueError for a path leaving it, and
        FileNotFoundError for one that is not a folder."""
        base = self._roots[root]
        relative = PurePosixPath(path.strip("/")) if path.strip("/") else PurePosixPath()
        if relative.is_absolute() or ".." in relative.parts:
            raise ValueError(f"not a path inside {root}: {path}")
        folder = base.joinpath(*relative.parts)
        # No link on the way: a link is listed, never entered.
        here = base
        for part in relative.parts:
            here = here / part
            if here.is_symlink():
                raise ValueError(f"a link, not followed: {path}")
        if not folder.is_dir():
            raise FileNotFoundError(f"no folder {path or '/'} in {root}")
        entries = [self._entry(child) for child in self._children(folder)]
        entries.sort(key=lambda e: (-e.size, e.name.lower()))
        return FolderListing(
            root=root,
            path=str(relative) if relative.parts else "",
            size=sum(e.size for e in entries),
            files=sum(e.files for e in entries),
            entries=entries,
        )

    def _entry(self, entry: os.DirEntry[str]) -> FolderEntry:
        info = entry.stat(follow_symlinks=False)
        modified = datetime.fromtimestamp(info.st_mtime, tz=UTC)
        if stat.S_ISLNK(info.st_mode):
            return FolderEntry(name=entry.name, kind="link", size=0, files=0, modified=modified)
        if stat.S_ISDIR(info.st_mode):
            size, files = self._measure(Path(entry.path))
            return FolderEntry(
                name=entry.name, kind="folder", size=size, files=files, modified=modified
            )
        return FolderEntry(
            name=entry.name, kind="file", size=info.st_size, files=1, modified=modified
        )

    @staticmethod
    def _children(folder: Path) -> list[os.DirEntry[str]]:
        try:
            with os.scandir(folder) as found:
                return list(found)
        except OSError:
            return []

    @classmethod
    def _measure(cls, folder: Path) -> tuple[int, int]:
        """Bytes and files under a folder, links not followed, unreadable parts skipped."""
        size = files = 0
        stack = [folder]
        while stack:
            for entry in cls._children(stack.pop()):
                try:
                    info = entry.stat(follow_symlinks=False)
                except OSError:
                    continue
                if stat.S_ISDIR(info.st_mode):
                    stack.append(Path(entry.path))
                elif stat.S_ISREG(info.st_mode):
                    size += info.st_size
                    files += 1
        return size, files
