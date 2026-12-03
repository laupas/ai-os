import os
import platform
import shutil
import subprocess
from pathlib import Path

# Not `com.aios.runner`: that was ai-os v1's own LaunchAgent, which must never be
# loaded again.
LABEL = "zone.aios.remote-runner"
UNIT = "aios-remote-runner.service"


class ServiceInstaller:
    """Starts `aios-runner run` at login and keeps it running: a LaunchAgent on
    macOS, a systemd user unit on Linux."""

    @staticmethod
    def program() -> str:
        found = shutil.which("aios-runner")
        if found is None:
            raise SystemExit("aios-runner is not on PATH; add ~/.local/bin and try again")
        return found

    def install(self) -> str:
        system = platform.system()
        if system == "Darwin":
            return self._launch_agent()
        if system == "Linux":
            return self._systemd()
        raise SystemExit(f"no service for {system}: start it with `aios-runner run`")

    def _launch_agent(self) -> str:
        logs = Path.home() / ".aios-runner"
        plist = Path.home() / "Library" / "LaunchAgents" / f"{LABEL}.plist"
        plist.parent.mkdir(parents=True, exist_ok=True)
        plist.write_text(
            f"""<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>Label</key><string>{LABEL}</string>
  <key>ProgramArguments</key>
  <array><string>{self.program()}</string><string>run</string></array>
  <key>EnvironmentVariables</key>
  <dict><key>PATH</key><string>{os.environ.get("PATH", "/usr/bin:/bin")}</string></dict>
  <key>RunAtLoad</key><true/>
  <key>KeepAlive</key><true/>
  <key>StandardOutPath</key><string>{logs}/runner.log</string>
  <key>StandardErrorPath</key><string>{logs}/runner.log</string>
</dict>
</plist>
"""
        )
        domain = f"gui/{os.getuid()}"
        subprocess.run(["launchctl", "bootout", f"{domain}/{LABEL}"], capture_output=True)
        subprocess.run(["launchctl", "bootstrap", domain, str(plist)], check=True)
        return f"started as the LaunchAgent {LABEL}; log in {logs}/runner.log"

    def _systemd(self) -> str:
        unit = Path.home() / ".config" / "systemd" / "user" / UNIT
        unit.parent.mkdir(parents=True, exist_ok=True)
        unit.write_text(
            f"""[Unit]
Description=ai-os runner
After=network-online.target

[Service]
ExecStart={self.program()} run
Environment=PATH={os.environ.get("PATH", "/usr/bin:/bin")}
Restart=always
RestartSec=5

[Install]
WantedBy=default.target
"""
        )
        subprocess.run(["systemctl", "--user", "daemon-reload"], check=True)
        subprocess.run(["systemctl", "--user", "enable", "--now", UNIT], check=True)
        return f"started as the systemd user unit {UNIT}; log with journalctl --user -u {UNIT}"
