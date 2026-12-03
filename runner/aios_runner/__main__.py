import argparse
import asyncio
import logging

from aios_runner.runner_client import RunnerClient
from aios_runner.runner_config import RunnerConfig
from aios_runner.runner_joiner import RunnerJoiner
from aios_runner.service_installer import ServiceInstaller


def main() -> None:
    parser = argparse.ArgumentParser(prog="aios-runner", description="A runner of ai-os.")
    commands = parser.add_subparsers(dest="command", required=True)
    join = commands.add_parser("join", help="join ai-os with a token from the console")
    join.add_argument("url", help="the address of ai-os")
    join.add_argument("token", help="the join token")
    join.add_argument("--service", action="store_true", help="also start it at login")
    join.add_argument("--run", action="store_true", help="then run here, in this terminal")
    commands.add_parser("run", help="connect and run what ai-os starts")
    commands.add_parser("service", help="start it at login (LaunchAgent / systemd)")
    commands.add_parser(
        "uninstall", help="stop it, remove the service, its key and folders, and itself"
    )
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    if args.command == "join":
        config = asyncio.run(RunnerJoiner.join(args.url, args.token))
        print(f"joined {config.url} as the runner {config.runner}")
        if args.service:
            print(ServiceInstaller().install())
        elif args.run:
            print("running in this terminal; stop with Ctrl+C, start again with: aios-runner run")
            _run(config)
        else:
            print("start it with: aios-runner run")
    elif args.command == "service":
        print(ServiceInstaller().install())
    elif args.command == "uninstall":
        for line in ServiceInstaller().uninstall():
            print(line)
    else:
        try:
            config = RunnerConfig.load()
        except FileNotFoundError:
            raise SystemExit("not joined yet: run the command from the console") from None
        _run(config)


def _run(config: RunnerConfig) -> None:
    try:
        asyncio.run(RunnerClient(config).run_forever())
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
