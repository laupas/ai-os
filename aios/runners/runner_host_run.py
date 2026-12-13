import asyncio
import dataclasses
import json
import logging
import uuid
from typing import Any

from claude_agent_sdk import ClaudeAgentOptions
from claude_agent_sdk._internal.transport import Transport

from aios.approvals.host_paths import HostPaths
from aios.approvals.host_scope import HostScope
from aios.engine.claude_credentials import VARIABLES
from aios.engine.host_run import HostRun
from aios.engine.session_files import SessionFiles
from aios.entities.runners.host_access import HostAccess
from aios.entities.runners.runner import Runner
from aios.runners.cli_command import CliCommand
from aios.runners.credential_sealer import CredentialSealer
from aios.runners.remote_cli_transport import RemoteCliTransport
from aios.runners.runner_link import RunnerLink
from aios.runners.runner_paths import RunnerPaths
from aios.runners.skill_bundle import SkillBundle

log = logging.getLogger(__name__)

# Where Claude Code keeps sign-ins and keys: never for the file tools, at any level
# below `full`. Bash reads them only from `shell` up, which is the point of it.
SECRET_PLACES = [
    "~/.aios-runner/**",
    "~/.ssh/**",
    "~/.aws/**",
    "~/.azure/**",
    "~/.gnupg/**",
    "~/.config/**",
    "~/.docker/**",
    "~/.kube/**",
    "~/.netrc",
    "~/.claude/**",
    "~/Library/Keychains/**",
]


class RunnerHostRun(HostRun):
    """One turn on a runner.

    The options lose what must not leave ai-os: every connector that is not an
    in-process server here (ai-os's own tools and the relayed connectors,
    `ConnectorRelay`, run here), and the Claude credentials, which travel sealed
    to the runner's key. Up to `files`, Bash runs in the CLI's sandbox
    and, like the file tools, may not read the home folder (`sandbox`) or the
    places that hold keys (`files`); `shell` still keeps the file tools out of
    those places.

    The session's transcript goes along from ai-os's copy (`SessionFiles`) and
    comes back after the turn, so the next turn resumes it wherever it runs. A
    transcript that cannot come back is dropped in ai-os: the copy there is
    behind, and resuming it would forget the turn.
    """

    def __init__(
        self,
        runner: Runner,
        link: RunnerLink,
        scope: HostScope,
        key: str,
        sealer: CredentialSealer,
        skills: SkillBundle,
        sdk_version: str,
        run_id: str | None = None,
        sessions: SessionFiles | None = None,
    ) -> None:
        self._sessions = sessions
        self._runner = runner
        self._link = link
        self._scope = scope
        self._key = key
        self._sealer = sealer
        self._skills = skills
        self._sdk_version = sdk_version
        self._run_id = run_id or uuid.uuid4().hex
        self._paths = RunnerPaths(link, self._run_id)

    @property
    def scope(self) -> HostScope:
        return self._scope

    @property
    def paths(self) -> HostPaths:
        return self._paths

    def adapt(self, options: ClaudeAgentOptions) -> ClaudeAgentOptions:
        servers = options.mcp_servers if isinstance(options.mcp_servers, dict) else {}
        access = self._scope.access
        deny = self._denied(access)
        prompt = options.system_prompt
        if isinstance(prompt, str):
            prompt = f"{prompt}\n\n{self._where()}"
        return dataclasses.replace(
            options,
            system_prompt=prompt,
            mcp_servers={
                name: config
                for name, config in servers.items()
                if isinstance(config, dict) and config.get("type") == "sdk"
            },
            # Subagents run there too only in the sandbox (`ClaudeOptionsFactory`).
            agents=options.agents if access is HostAccess.SANDBOX else {},
            cwd=None,
            sandbox=(
                {
                    "enabled": True,
                    "autoAllowBashIfSandboxed": False,
                    "allowUnsandboxedCommands": False,
                }
                if access.sandboxed
                else None
            ),
            settings=json.dumps({"permissions": {"deny": deny}}) if deny else None,
        )

    def _where(self) -> str:
        """Tells the agent that it runs on the runner, not in ai-os: without it,
        it takes its tools for ai-os's and goes looking for the runner."""
        scope = self._scope
        lines = [
            "# Where you run",
            f"- You run on the computer `{scope.runner}` ({self._link.platform or 'unknown'}),"
            " a runner of ai-os. Your built-in tools (Bash, the file tools) act on this"
            " computer itself; nothing has to be handed on to reach it.",
            f"- Your working folder is `{scope.workdir}`. Access: `{scope.access.value}`.",
        ]
        if scope.access is HostAccess.SANDBOX:
            lines.append("- You reach only your working folder; Bash runs in a sandbox.")
        elif scope.access is HostAccess.FILES:
            lines.append("- Bash runs in a sandbox. Shared folders:")
        elif scope.access is HostAccess.SHELL:
            lines.append("- Bash runs on the computer. The file tools reach these folders:")
        if scope.access in {HostAccess.FILES, HostAccess.SHELL}:
            for root in [*scope.read_roots, *scope.write_roots] or ["(none)"]:
                lines.append(f"  - `{root}`")
        if not scope.shell:
            lines.append("- You have no Bash here, so you cannot run commands.")
        lines.append("- Commands may need a person's approval first; that is asked for you.")
        return "\n".join(lines)

    @staticmethod
    def _denied(access: HostAccess) -> list[str]:
        if access is HostAccess.FULL:
            return []
        places = ["~/**"] if access is HostAccess.SANDBOX else SECRET_PLACES
        return [f"{tool}({place})" for place in places for tool in ("Read", "Edit")]

    def transport(self, options: ClaudeAgentOptions) -> Transport:
        env = {k: v for k, v in options.env.items() if k not in VARIABLES.values()}
        credentials = {k: v for k, v in options.env.items() if k in VARIABLES.values() and v}
        if not self._runner.public_key:
            raise RuntimeError(f"the runner {self._runner.id} has no key; let it join again")
        start: dict[str, Any] = {
            "key": self._key,
            "args": CliCommand.args(options),
            "env": {
                **env,
                "CLAUDE_CODE_ENTRYPOINT": "sdk-py",
                "CLAUDE_AGENT_SDK_VERSION": self._sdk_version,
                "CLAUDE_CODE_SDK_READS_SESSION_STATE": "1",
            },
            "sealed": self._sealer.seal(self._runner.public_key, credentials),
            "access": self._scope.access.value,
            "skills": self._skills.files(list(options.skills or [])),
        }
        if self._carries() and options.resume:
            # None tells the runner to drop its own copy: it may be behind.
            files = self._sessions.read(options.resume)  # type: ignore[union-attr]
            start["session"] = {"id": options.resume, "files": files}
        return RemoteCliTransport(self._link, self._run_id, start, options.max_buffer_size or 0)

    async def keep_session(self, session_id: str | None) -> None:
        if not session_id or not self._carries():
            return
        sessions = self._sessions
        assert sessions is not None
        try:
            files = await self._link.session(self._key, session_id)
            await asyncio.to_thread(sessions.write, session_id, files)
        except Exception as exc:
            log.warning(
                "could not bring session %s back from runner %s (%s); ai-os's copy is dropped",
                session_id,
                self._runner.id,
                exc,
            )
            await asyncio.to_thread(sessions.drop, session_id)

    def _carries(self) -> bool:
        return self._sessions is not None and self._link.sessions
