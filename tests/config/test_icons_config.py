import pytest
from pydantic import ValidationError

from aios.config.app_config import AppConfig
from aios.config.icons_config import IconsConfig


def test_an_icon_is_a_shortcode_with_or_without_colons() -> None:
    icons = IconsConfig(started=":rocket:", trigger=" bell ", workflow="", webhook=None)  # type: ignore[arg-type]
    assert icons.mark("started") == ":rocket: "
    assert icons.mark("trigger") == ":bell: "
    assert icons.mark("workflow") == ""  # empty: no icon
    assert icons.mark("webhook") == ""
    assert IconsConfig().mark("background_agent") == ":robot_face: "


def test_aios_yaml_reads_icons_and_teams_emoji() -> None:
    config = AppConfig.model_validate(
        {
            "icons": {"update_available": "tada"},
            "channels": {"teams": {"emoji": {":partyparrot:": "🦜"}}},
        }
    )
    assert config.icons.update_available == "tada"
    assert config.icons.done == "white_check_mark"
    assert config.channels["teams"].emoji == {"partyparrot": "🦜"}


def test_an_unknown_icon_is_refused() -> None:
    with pytest.raises(ValidationError):
        AppConfig.model_validate({"icons": {"startd": "rocket"}})
