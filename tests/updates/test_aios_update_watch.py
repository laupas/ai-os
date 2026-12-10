from datetime import timedelta

from aios.config.aios_updates_config import AiosUpdatesConfig
from aios.updates.aios_update_state_file import AiosUpdateStateFile
from aios.updates.aios_update_watch import AiosUpdateWatch
from aios.updates.latest_release import LatestRelease
from tests.fakes.fake_clock import FakeClock
from tests.fakes.fake_release_source import FakeReleases
from tests.fakes.recording_store_update_notifier import RecordingStoreUpdateNotifier


def _watch(tmp_path, config: AiosUpdatesConfig | None = None, current: str = "2.4.0"):
    releases = FakeReleases()
    notices = RecordingStoreUpdateNotifier()
    clock = FakeClock()
    holder = {"config": config or AiosUpdatesConfig()}
    watch = AiosUpdateWatch(
        releases,
        notices,
        AiosUpdateStateFile(tmp_path / "aios-updates.json"),
        clock,
        lambda: holder["config"],
        lambda: "Europe/Zurich",
        current,
    )
    return watch, releases, notices, clock, holder


async def test_a_newer_version_is_told_once_until_a_newer_one_comes(tmp_path) -> None:
    watch, releases, notices, _, _ = _watch(tmp_path, AiosUpdatesConfig(hint="pull the image"))

    outcome = await watch.check_now()
    assert outcome.latest == "2.4.0" and not outcome.newer and notices.sent == []

    releases.release = LatestRelease(version="2.10.0", notes="Teams sending", url="https://x/r")
    outcome = await watch.check_now()
    assert outcome.newer
    assert len(notices.sent) == 1
    text = notices.sent[0]
    assert "2.10.0 is available" in text and "runs 2.4.0" in text
    assert "Teams sending" in text and "https://x/r" in text and "To update: pull the image" in text

    await watch.check_now()
    assert len(notices.sent) == 1  # told already

    releases.release = LatestRelease(version="2.11.0")
    await watch.check_now()
    assert len(notices.sent) == 2 and "2.11.0" in notices.sent[1]


async def test_an_older_or_unreadable_version_tells_nothing(tmp_path) -> None:
    watch, releases, notices, _, _ = _watch(tmp_path, current="2.5.0")
    releases.release = LatestRelease(version="2.4.0")
    assert not (await watch.check_now()).newer

    releases.release = None
    outcome = await watch.check_now()
    assert outcome.error == "GitHub could not be reached" and outcome.latest is None
    assert notices.sent == []
    assert watch.status()["last"]["error"] == "GitHub could not be reached"


async def test_the_first_tick_checks_at_once_then_waits_for_the_schedule(tmp_path) -> None:
    watch, releases, _, clock, _ = _watch(tmp_path, AiosUpdatesConfig(repo="someone/fork"))

    await watch.tick()
    assert releases.asked == ["someone/fork"]
    await watch.tick()
    assert len(releases.asked) == 1  # the next run is the next Monday at 06:00

    clock.advance(timedelta(days=8))
    await watch.tick()
    assert len(releases.asked) == 2


async def test_switched_off_it_checks_only_when_asked(tmp_path) -> None:
    watch, releases, _, _, _ = _watch(tmp_path, AiosUpdatesConfig(enabled=False))
    await watch.tick()
    assert releases.asked == []
    assert watch.status()["next_run_at"] is None

    await watch.check_now()
    assert len(releases.asked) == 1


async def test_status_compares_with_the_version_running_now(tmp_path) -> None:
    watch, releases, _, _, _ = _watch(tmp_path)
    releases.release = LatestRelease(version="2.5.0")
    await watch.check_now()
    assert watch.status()["last"]["newer"] is True

    # Updated to 2.5.0 since: the same state no longer calls it newer.
    updated, *_ = _watch(tmp_path, current="2.5.0")
    status = updated.status()
    assert status["current"] == "2.5.0" and status["last"]["newer"] is False
