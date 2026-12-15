import os
from pathlib import Path

from aios.storage.storage_name import StorageName


class ConnectorTokenFiles:
    """The current access token of each sign-in a turn uses, one file per sign-in,
    so a code connector can read it again before every call.

    A turn's connector process gets its token in its environment once, at start,
    and keeps that copy for as long as the turn runs: past a renewal, an approval
    that waited, a long workflow. The file is rewritten whenever the sign-in is
    renewed, so a server that reads `AIOS_ACCESS_TOKEN_FILE` always has the token
    ai-os has now. Each file is replaced in one step, so a reader never sees half
    a token.

    The files are decrypted copies: keep the directory on a tmpfs (it sits in
    `AIOS_VARIABLE_FILES_DIR`), mode 0700, each file 0600. Only `ConnectorTokens`
    writes them."""

    def __init__(self, directory: Path) -> None:
        self._dir = Path(directory)

    def path_of(self, token_id: str) -> Path:
        return self._dir / StorageName.check(token_id)

    def write(self, token_id: str, access_token: str) -> Path:
        """Writes the token, unless the file already holds it, and returns its path."""
        path = self.path_of(token_id)
        if path.exists() and path.read_text(encoding="utf-8") == access_token:
            return path
        self._dir.mkdir(parents=True, exist_ok=True, mode=0o700)
        part = path.with_name(f".{path.name}.part")
        fd = os.open(part, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(access_token)
        os.replace(part, path)
        return path

    def refresh(self, token_id: str, access_token: str) -> None:
        """Rewrites the file of a sign-in a turn has used; writes none for the others."""
        if self.path_of(token_id).exists():
            self.write(token_id, access_token)

    def remove(self, token_id: str) -> None:
        self.path_of(token_id).unlink(missing_ok=True)
