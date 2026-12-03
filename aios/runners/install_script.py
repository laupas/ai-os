import shlex

TEMPLATE = """#!/bin/sh
# Makes this computer a runner of ai-os: installs the runner client (with uv)
# and joins with the token given. Run it as the user agents should act as.
set -eu
AIOS_URL={url}
WHEEL={wheel}
if [ $# -lt 1 ]; then
  echo "usage: curl -fsSL $AIOS_URL/hooks/runner/install.sh | sh -s -- TOKEN [--service|--run]" >&2
  exit 2
fi
if ! command -v uv >/dev/null 2>&1; then
  curl -LsSf https://astral.sh/uv/install.sh | sh
fi
PATH="$HOME/.local/bin:$PATH"
# The wheel keeps its name from build to build: fetch it again, never from uv's cache.
uv tool install --force --python 3.12 "$AIOS_URL/hooks/runner/$WHEEL" \\
  --refresh-package aios-runner --reinstall-package aios-runner \\
  --with {sdk}
aios-runner join "$AIOS_URL" "$@"
"""


class InstallScript:
    """The shell script behind the one-line install command: it installs the
    client this ai-os serves, with the Claude Agent SDK of the version ai-os runs,
    so the CLI on the runner speaks the protocol of the SDK here."""

    @staticmethod
    def render(url: str, wheel: str, sdk_version: str) -> str:
        return TEMPLATE.format(
            url=shlex.quote(url),
            wheel=shlex.quote(wheel),
            sdk=shlex.quote(f"claude-agent-sdk=={sdk_version}"),
        )

    @staticmethod
    def command(url: str, token: str, background: bool = True) -> str:
        """`background`: started now and at every login (LaunchAgent, systemd);
        otherwise it runs in the terminal it was started in, until that closes."""
        flag = "--service" if background else "--run"
        return f"curl -fsSL {url}/hooks/runner/install.sh | sh -s -- {token} {flag}"

    UNINSTALL = "aios-runner uninstall"
    """Run on the computer: stops it and removes the service, key, folders and client."""
