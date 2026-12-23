import tempfile
from pathlib import Path

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

_REPO_DIR = Path(__file__).resolve().parents[2]
CONFIG_FILE_NAME = "aios.yaml"


class Settings(BaseSettings):
    """Environment: where things are, and every secret. Nothing here is personal data."""

    model_config = SettingsConfigDict(extra="ignore")

    data_dir: Path = Field(Path("/data"), alias="AIOS_DATA_DIR")
    config_dir_override: Path | None = Field(None, alias="AIOS_CONFIG_DIR")
    """The configuration repository, when it is not `<data>/config`: on a disk or
    share of its own."""
    storages_dir_override: Path | None = Field(None, alias="AIOS_STORAGES_DIR")
    """The storages' files, when they are not under `<data>/storages`: they are what
    grows, so they may live on a bigger disk or a share of their own."""
    config_file: Path | None = Field(None, alias="AIOS_CONFIG_FILE")
    repo_dir: Path = Field(_REPO_DIR, alias="AIOS_REPO_DIR")
    log_level: str = Field("INFO", alias="AIOS_LOG_LEVEL")
    wasi_python: Path = Field(Path("/opt/wasi-python"), alias="AIOS_WASI_PYTHON")
    """Python built for WebAssembly, for `run_python` (`WasiPython`); the image has
    it here. Without it the tool says it cannot run."""

    # The channels' tokens and addresses (SLACK_BOT_TOKEN, SIGNAL_SENDER, …) are
    # not read here: each channel type reads its own, as Variables or from here.

    # Transcription (AIOS_TRANSCRIBE_PROVIDER, OPENAI_API_KEY, AZURE_OPENAI_*, …) is
    # read by the transcriber itself, as Variables (Settings → Voice) or from here.

    config_remote: str | None = Field(None, alias="AIOS_CONFIG_REMOTE")
    """The configuration repository to clone when the data dir has none: how a new
    machine gets its whole configuration back. Signed in with one of the next two."""
    config_ssh_key: str | None = Field(None, alias="AIOS_CONFIG_SSH_KEY")
    config_token: str | None = Field(None, alias="AIOS_CONFIG_TOKEN")

    initial_config: str | None = Field(None, alias="AIOS_INITIAL_CONFIG")
    """The first `config.yaml` (YAML or JSON), for a data dir with neither a
    repository nor a remote to clone: how a one-shot deployment (a cloud template)
    sets the owner and the login before the first start. Ignored afterwards."""
    owner_password: str | None = Field(None, alias="AIOS_OWNER_PASSWORD")
    """The owner's first console password, for `web.auth.mode: password` from the
    first start. Set only while no user has a password."""

    variable_files: Path | None = Field(None, alias="AIOS_VARIABLE_FILES_DIR")
    """Where `${file:NAME}` values are written; best a tmpfs, so a decrypted copy
    never reaches a disk. Never inside the data dir. Default: a folder in the system's
    temporary directory."""

    secrets_key: str | None = Field(None, alias="AIOS_SECRETS_KEY")
    """Required. Encrypts the secrets stored in the data dir (variables, connector
    sign-ins, the configuration remote's key): a Fernet key or a long generated
    password, kept outside the data dir (`SecretsKeySource`)."""
    secrets_key_previous: str | None = Field(None, alias="AIOS_SECRETS_KEY_PREVIOUS")
    """The key before `secrets_key`, only while replacing it: ai-os moves every secret
    onto the new key at start, then this is removed."""

    claude_config_dir: Path | None = Field(None, alias="CLAUDE_CONFIG_DIR")
    """Where the Claude CLI keeps its sign-in and the agents' session transcripts; the
    data cleanup deletes old transcripts only here, never in a home folder."""

    @model_validator(mode="after")
    def _roots_apart(self) -> "Settings":
        """A configuration or storage root set on its own is absolute and apart from
        the data dir, the other root and ai-os's code: each may be on a disk of its
        own, and a backup, a restore and the agents' file guard treat each as a whole.
        Without either, nothing changes from a single data dir."""
        own = {
            name: root
            for name, root in (
                ("AIOS_CONFIG_DIR", self.config_dir_override),
                ("AIOS_STORAGES_DIR", self.storages_dir_override),
            )
            if root is not None
        }
        for name, root in own.items():
            if not root.is_absolute():
                raise ValueError(f"{name} must be an absolute path, not {root}")
        others = {"AIOS_DATA_DIR": self.data_dir.absolute(), "ai-os's code": self.repo_dir}
        named = list(own.items())
        for i, (name, root) in enumerate(named):
            for other, other_root in [*others.items(), *named[i + 1 :]]:
                if _overlap(root, other_root):
                    raise ValueError(f"{name} ({root}) and {other} ({other_root}) overlap")
        return self

    def resolved_config_file(self) -> Path:
        """`aios.yaml` in the configuration repository; before that exists, the
        data dir's `config.yaml`, which the first start moves into the repository."""
        if self.config_file:
            return self.config_file
        in_repo = self.config_dir() / CONFIG_FILE_NAME
        return in_repo if in_repo.exists() else self.legacy_config_file()

    def legacy_config_file(self) -> Path:
        return self.data_dir / "config.yaml"

    def config_dir(self) -> Path:
        """The configuration repository: agents, skills, connectors, triggers."""
        return self.config_dir_override or self.data_dir / "config"

    def storages_dir(self) -> Path:
        """Where the storages keep their files, one folder per storage."""
        return self.storages_dir_override or self.data_dir / "storages"

    def protected_dirs(self) -> list[Path]:
        """What agents' file tools and knowledge's folder sources may never reach:
        the data dir, the configuration, the storages (reached only through the
        storage tools), ai-os's code, the decrypted variable files and the CLI's home."""
        return [
            self.data_dir,
            self.config_dir(),
            self.storages_dir(),
            self.repo_dir,
            self.variable_files_dir(),
            Path.home() / ".claude",
        ]

    def secrets_key_file(self) -> Path:
        """The key an older ai-os generated when `AIOS_SECRETS_KEY` was not set."""
        return self.data_dir / "secrets.key"

    def variable_files_dir(self) -> Path:
        """Where `${file:NAME}` variables are written for the MCP servers that read them."""
        return self.variable_files or Path(tempfile.gettempdir()) / "aios-variable-files"

    def legacy_variable_files_dir(self) -> Path:
        """Where an older ai-os wrote them: removed at start."""
        return self.data_dir / "variable-files"

    def known_hosts_file(self) -> Path:
        """SSH host keys of the configuration repository's remote, learnt on first use."""
        return self.data_dir / "git" / "known_hosts"

    def log_file(self) -> Path:
        return self.data_dir / "logs" / "aios.log"

    def startup_notice_file(self) -> Path:
        return self.data_dir / "startup_notice"

    def uncommitted_notice_file(self) -> Path:
        """The uncommitted configuration files the owners were already told about."""
        return self.data_dir / "uncommitted_notice.json"

    def store_updates_file(self) -> Path:
        """The scheduled Store check's state: when it last ran, what it told."""
        return self.data_dir / "store-updates.json"

    def cleanup_file(self) -> Path:
        """The data cleanup's state: when it last ran, what it deleted."""
        return self.data_dir / "cleanup.json"

    def memory_consolidation_file(self) -> Path:
        """Memory consolidation's schedule state: when it was switched on, when it ran."""
        return self.data_dir / "memory-consolidation.json"

    def aios_updates_file(self) -> Path:
        """The ai-os update check's state: when it last ran, which version it told."""
        return self.data_dir / "aios-updates.json"


def _overlap(a: Path, b: Path) -> bool:
    return a == b or a in b.parents or b in a.parents
