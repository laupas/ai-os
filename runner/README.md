# aios-runner

The client that makes a computer a runner of ai-os: agents whose `runs_on` labels
it has run their Claude CLI here, while ai-os decides every tool call.

Install it with the command the console shows (Runners, Add runner):

```
curl -fsSL https://<ai-os>/hooks/runner/install.sh | sh -s -- <join-token> --service
```

That installs this package with `uv tool`, joins (a key pair is made here, the
private key never leaves `~/.aios-runner/`), and with `--service` starts it at
login (a LaunchAgent on macOS, a systemd user unit on Linux). With `--run`
instead it runs only in that terminal, until it closes; with neither, start it
later with `aios-runner run`, or `aios-runner service` to install the login service
afterwards.

To remove it, remove the runner in the console first (its connection ends and its
secret stops working), then run `aios-runner uninstall`: it stops the client and
removes its service, key, folders and itself.

What an agent may reach here is its host access, at most what the runner allows
in the console: `sandbox` (its own folder under `/tmp/aios-runner-<uid>/`, Bash in
the operating system's sandbox), `files` (also the folders shared in the console),
`shell` (Bash without sandbox) and `full`.

Bash is offered only where the sandbox is available (`sandbox-exec` on macOS,
bubblewrap on Linux) or from `shell` up. Every tool call is still decided by ai-os.
