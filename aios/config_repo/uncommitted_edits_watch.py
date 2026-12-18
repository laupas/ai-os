import asyncio
import json
import logging
from pathlib import Path

from aios.bootstrap.background_service import BackgroundService
from aios.channels.owner_notice import OwnerNotice
from aios.config_repo.git_document_store import GitDocumentStore

log = logging.getLogger(__name__)

SETTINGS = "Settings → Branches"


class UncommittedEditsWatch(BackgroundService):
    """Keeps an eye on the files of the running branch that no commit holds.

    First, should the running branch have no commit while the remote has it (a
    switch that stopped half-way), it sets the branch to the remote's
    (`GitRepository.adopt_remote_branch`) and tells the owners. Then it puts back
    git's index where it lost track of files that are on disk
    just as committed (`GitRepository.repair_index`), and tells the owners, since
    that should never happen. Then, when files are left that differ from the
    commit (changed, deleted or new on disk), it tells the owners once per new
    file: ai-os runs the committed version and ignores those edits, which nobody
    notices otherwise. The files already told are kept in `marker`, so a restart
    does not tell them again; once the edits are gone, the next ones are told anew.
    Best effort: a failure is logged and the watch goes on.
    """

    def __init__(
        self,
        store: GitDocumentStore,
        owners: OwnerNotice,
        marker: Path,
        interval_seconds: float = 30,
    ) -> None:
        self._store = store
        self._repo = store.repo
        self._owners = owners
        self._marker = Path(marker)
        self._interval = interval_seconds

    async def run(self) -> None:
        while True:
            await self.check()
            await asyncio.sleep(self._interval)

    async def check(self) -> None:
        try:
            await self._check()
        except Exception:
            log.exception("checking the uncommitted edits failed")

    async def _check(self) -> None:
        if not self._repo.exists():
            return
        repaired: list[str] = []
        edits: list[dict[str, str]] = []
        async with self._store.lock:
            adopted = await asyncio.to_thread(self._repo.adopt_remote_branch)
            branch = await asyncio.to_thread(self._repo.current_branch)
            born = await asyncio.to_thread(self._repo.head) is not None
            if born:
                repaired = await asyncio.to_thread(self._repo.repair_index)
                edits = await asyncio.to_thread(self._repo.uncommitted)
        if adopted is not None:
            log.warning("%s had no commit; set it to the remote's %s", branch, adopted[:8])
            await self._owners.send(
                f":warning: the configuration's branch {branch} had no commit, so nothing "
                f"could be committed or pushed. ai-os has set it to the remote's {branch} "
                f"({adopted[:8]}); no file changed, and what differs from it is listed in "
                f"{SETTINGS} to commit or discard."
            )
        if not born:
            return
        if repaired:
            log.warning("repaired git's index for %s", ", ".join(repaired))
            await self._owners.send(
                f":warning: git's index of the configuration had lost track of "
                f"{len(repaired)} file(s) on {branch} although they were unchanged on "
                f"disk; ai-os has put it back and nothing was lost. This can happen when "
                f"two ai-os processes work on one data dir at the same time."
            )
        told = self._told()
        paths = {e["path"] for e in edits}
        if paths - told:
            await self._owners.send(self._text(branch, edits))
        if paths != told:
            self._remember(paths)

    @staticmethod
    def _text(branch: str, edits: list[dict[str, str]]) -> str:
        deleted = sum(1 for e in edits if e["status"] == "D")
        new = sum(1 for e in edits if e["status"] == "?")
        changed = len(edits) - deleted - new
        counts = ", ".join(
            f"{n} {label}"
            for n, label in [(deleted, "deleted"), (changed, "changed"), (new, "new")]
            if n
        )
        return (
            f":warning: {len(edits)} file(s) of the configuration on {branch} differ from "
            f"its last commit ({counts}). ai-os runs the committed version and ignores "
            f"them until they are committed or discarded: see {SETTINGS} in the console."
        )

    def _told(self) -> set[str]:
        try:
            return set(json.loads(self._marker.read_text()))
        except (FileNotFoundError, ValueError):
            return set()

    def _remember(self, paths: set[str]) -> None:
        self._marker.parent.mkdir(parents=True, exist_ok=True)
        self._marker.write_text(json.dumps(sorted(paths)))
