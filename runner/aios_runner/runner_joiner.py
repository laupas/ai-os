import aiohttp

from aios_runner.credential_opener import CredentialOpener
from aios_runner.runner_config import RunnerConfig


class RunnerJoiner:
    """Trades a join token from the console for this runner's secret, with a key
    pair made here: ai-os keeps only the public key."""

    @staticmethod
    async def join(url: str, token: str) -> RunnerConfig:
        private, public = CredentialOpener.new_key()
        async with (
            aiohttp.ClientSession() as session,
            session.post(
                url.rstrip("/") + "/hooks/runner/join",
                json={"token": token, "public_key": public},
            ) as response,
        ):
            if response.status == 404:
                raise SystemExit("the join token is wrong, used or expired: ask for a new one")
            response.raise_for_status()
            answer = await response.json()
        config = RunnerConfig(
            url=url.rstrip("/"),
            runner=str(answer["runner"]),
            secret=str(answer["secret"]),
            private_key=private,
        )
        config.save()
        return config
