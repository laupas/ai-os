import asyncio
import logging

import aiohttp

from aios.common.clock import Clock
from aios.entities.storages.storage import Storage
from aios.entities.storages.sync_result import SyncResult
from aios.entities.storages.sync_state import SyncState
from aios.entities.storages.synced_file import SyncedFile
from aios.entities.users.permission import Permission
from aios.entities.users.user import User
from aios.knowledge.glob_pattern import GlobPattern
from aios.storage.collection import Collection
from aios.storages.storage_author import StorageAuthor
from aios.storages.storage_file_error import StorageFileError
from aios.storages.storage_files import StorageFiles
from aios.storages.storage_path import StoragePath
from aios.storages.sync.connector_token_source import ConnectorTokenSource
from aios.storages.sync.remote_file import RemoteFile
from aios.storages.sync.retrying_call import RetryingCall
from aios.storages.sync.storage_sync_error import StorageSyncError
from aios.storages.sync.sync_provider import SyncProvider
from aios.storages.sync.sync_providers import SyncProviders
from aios.storages.sync.sync_state_file import SyncStateFile
from aios.storages.sync.token_rejected import TokenRejected
from aios.users.authorizer import Authorizer

log = logging.getLogger(__name__)

SAVE_EVERY = 20


class StorageSync:
    """Mirrors a storage's source folder into it, one way, as one user: what is new
    or changed there is fetched, what is gone is deleted, the rest is left alone
    (told apart by the service's version tag, `SyncState`). It reads with that
    user's own sign-in to the storage's connector, so the storage shows what that user
    may see in that folder and nothing beyond it, and only an administrator's
    sign-in is used.

    One run per storage at a time; listeners (knowledge) hear of it once, at the end.
    The state is saved as the run goes, so a run cut short leaves what it fetched
    and the next one goes on from there. Synced files keep no versions: the source
    keeps its own history."""

    def __init__(
        self,
        storages: Collection[Storage],
        files: StorageFiles,
        providers: SyncProviders,
        tokens: ConnectorTokenSource,
        state: SyncStateFile,
        authorizer: Authorizer,
        clock: Clock,
    ) -> None:
        self._storages = storages
        self._files = files
        self._providers = providers
        self._tokens = tokens
        self._state = state
        self._authorizer = authorizer
        self._clock = clock
        self._running: set[str] = set()

    def running(self, storage: str) -> bool:
        return storage in self._running

    async def run(self, name: str, user: User) -> SyncResult:
        if name in self._running:
            raise StorageSyncError(f"a sync of {name} is still running", busy=True)
        self._running.add(name)
        state = self._state.read(name) if self._storages.get(name) else SyncState()
        try:
            result = await self._run(name, user, state)
        except StorageSyncError as exc:
            self._finish(name, user, state, None, str(exc))
            raise
        except (aiohttp.ClientError, TimeoutError) as exc:
            message = f"the service could not be reached: {exc or type(exc).__name__}"
            self._finish(name, user, state, None, message)
            raise StorageSyncError(message) from exc
        finally:
            self._running.discard(name)
        self._finish(name, user, state, result, None)
        return result

    async def _run(self, name: str, user: User, state: SyncState) -> SyncResult:
        storage = self._storages.get(name)
        if storage is None or storage.sync is None:
            raise StorageSyncError(f"the storage {name} mirrors no folder")
        if not self._authorizer.has(user, Permission.ADMINISTER):
            raise StorageSyncError(f"a sync runs only as an administrator, not as {user.name}")
        source = storage.sync
        provider = self._providers.for_url(source.url)
        if provider is None:
            raise StorageSyncError("the address is neither SharePoint, OneDrive nor Google Drive")
        token = await self._tokens.token(source.connector, user, provider)
        state.running = True
        self._state.write(name, state)

        async def renewed() -> str:
            return await self._tokens.token(source.connector, user, provider, renew=True)

        call = RetryingCall(token, renewed)
        listing = await call(lambda t: provider.list(source.url, t))
        if state.source != source.url:
            state.files = {}
            state.source = source.url
        patterns = [GlobPattern(p) for p in source.include or ["**/*"]]
        result = SyncResult(skipped=list(listing.skipped))
        wanted = {f.path: f for f in listing.files if any(p.matches(f.path) for p in patterns)}
        present = self._files.file_paths(name)
        async with self._files.batch(name):
            for count, remote in enumerate(wanted.values(), start=1):
                await self._fetch(storage, provider, call, remote, state, present, result, user)
                if count % SAVE_EVERY == 0:
                    self._state.write(name, state)
            for path in sorted(present - set(wanted)):
                await self._files.delete(name, path, StorageAuthor(synced_from=source.connector))
                state.files.pop(path, None)
                result.removed += 1
            await asyncio.to_thread(self._files.prune_folders, name)
        for path in list(state.files):
            if path not in wanted:
                state.files.pop(path)
        return result

    async def _fetch(
        self,
        storage: Storage,
        provider: SyncProvider,
        call: RetryingCall,
        remote: RemoteFile,
        state: SyncState,
        present: set[str],
        result: SyncResult,
        user: User,
    ) -> None:
        assert storage.sync is not None
        try:
            path = StoragePath.of(remote.path)
        except StorageFileError as exc:
            result.skipped.append(f"{remote.path}: {exc}")
            return
        known = state.files.get(path)
        if (
            known is not None
            and path in present
            and known.remote_id == remote.remote_id
            and known.version == remote.version
        ):
            result.unchanged += 1
            return
        limit = self._files.max_bytes()
        if remote.size is not None and remote.size > limit:
            result.skipped.append(f"{path}: larger than {limit // 1024**2} MB")
            return
        try:
            data = await call(lambda t: provider.download(remote, t, limit))
            await self._files.write(
                storage.id,
                path,
                data,
                StorageAuthor(
                    user_id=user.id,
                    synced_from=storage.sync.connector,
                    source_url=remote.web_url,
                ),
            )
        except (StorageSyncError, StorageFileError, aiohttp.ClientError, TimeoutError) as exc:
            if isinstance(exc, TokenRejected):
                raise
            result.errors.append(f"{path}: {exc or type(exc).__name__}")
            return
        if path in present:
            result.changed += 1
        else:
            result.added += 1
        state.files[path] = SyncedFile(
            remote_id=remote.remote_id, version=remote.version, size=len(data)
        )

    def _finish(
        self, name: str, user: User, state: SyncState, result: SyncResult | None, error: str | None
    ) -> None:
        if self._storages.get(name) is None:
            return
        state.running = False
        state.last_run_at = self._clock.now()
        state.last_user = user.id
        state.last_result = result
        state.error = error
        self._state.write(name, state)
        log.info("sync of %s: %s", name, error or (result.summary() if result else ""))
