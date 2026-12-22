import logging
import shutil

import yaml

from aios.config.settings import CONFIG_FILE_NAME, Settings
from aios.config_repo.current_author import AIOS
from aios.config_repo.git_credentials import GitCredentials
from aios.config_repo.git_repository import GitRepository

log = logging.getLogger(__name__)

FIRST_CONFIG = """\
# Written on the first start. The console signs people in with a name and a
# password, then a code from an authenticator app or their chat. The owner's first
# password is AIOS_OWNER_PASSWORD, or one ai-os makes and logs once.
web:
  auth:
    logins: [password]
"""


class ConfigRepoBootstrap:
    """Runs before anything reads the configuration, since `aios.yaml` is itself in
    the repository.

    A data dir without a repository clones it from `AIOS_CONFIG_REMOTE` when that is
    set: that is the whole of moving ai-os to a new machine. An existing repository
    without `aios.yaml` gets the data dir's `config.yaml` moved into it, in a commit.
    A data dir with neither gets `config.yaml` from `AIOS_INITIAL_CONFIG`, which the
    new repository then takes in. A deployment template sends it as JSON; it is
    written as block YAML, the form the console edits a section of.

    An `aios.yaml` that is committed but missing or blank on disk (a write that
    failed half way on a network share) is put back from the last commit: ai-os
    would otherwise refuse to start, having no login (`LoginMissing`).

    A brand new data dir (no repository, no `config.yaml`, nothing to clone or take
    from the environment) gets a `config.yaml` with the password login, so a first
    start needs no file and still lets nobody in unasked.
    """

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._repo = GitRepository(settings.config_dir())

    def run(self) -> None:
        if not self._repo.exists() and self._settings.config_remote:
            self._clone()
        if not self._repo.exists() and self._settings.initial_config:
            self._write_initial_config()
        if not self._repo.exists() and not self._settings.config_file:
            self._write_first_config()
        if self._repo.exists() and self._repo.head():
            self._move_config_file()
            self._restore_config_file()

    def _restore_config_file(self) -> None:
        if self._settings.config_file:
            return
        target = self._repo.root / CONFIG_FILE_NAME
        if target.is_file() and target.read_text(encoding="utf-8").strip():
            return
        committed = self._repo.show("HEAD", CONFIG_FILE_NAME)
        if not committed or not committed.strip():
            return
        state = "empty" if target.exists() else "missing"
        target.write_text(committed, encoding="utf-8")
        log.warning("%s was %s on disk; put back the committed version", CONFIG_FILE_NAME, state)

    def _write_first_config(self) -> None:
        target = self._settings.legacy_config_file()
        if target.exists():
            return
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(FIRST_CONFIG)
        log.info("wrote %s with the password login for a new installation", target)

    def _write_initial_config(self) -> None:
        target = self._settings.legacy_config_file()
        if target.exists():
            return
        target.parent.mkdir(parents=True, exist_ok=True)
        text = (self._settings.initial_config or "").strip()
        try:
            loaded = yaml.safe_load(text)
        except yaml.YAMLError:
            loaded = None  # left as it is, for the configuration check to report
        if isinstance(loaded, dict):
            text = yaml.safe_dump(loaded, sort_keys=False, allow_unicode=True).strip()
        target.write_text(text + "\n")
        log.info("wrote %s from AIOS_INITIAL_CONFIG", target)

    def _clone(self) -> None:
        url = self._settings.config_remote or ""
        with GitCredentials.env(
            self._settings.config_ssh_key,
            self._settings.config_token,
            self._settings.known_hosts_file(),
        ) as env:
            self._repo.clone(url, env)
        log.info("cloned the configuration repository from %s", url)

    def _move_config_file(self) -> None:
        target = self._repo.root / CONFIG_FILE_NAME
        legacy = self._settings.legacy_config_file()
        if target.exists() or not legacy.exists() or self._settings.config_file:
            return
        shutil.copyfile(legacy, target)
        self._repo.commit(
            [CONFIG_FILE_NAME], f"{CONFIG_FILE_NAME}: moved in from the data dir", AIOS
        )
        legacy.rename(legacy.with_name("config.yaml.moved-to-repository"))
        log.info("moved %s into the configuration repository as %s", legacy, CONFIG_FILE_NAME)
