import pytest
from pydantic import ValidationError

from aios.config.app_config import AppConfig


def test_budgets_are_read_from_aios_yaml() -> None:
    config = AppConfig.model_validate(
        {
            "budgets": {
                "warn_at": 0.9,
                "users": {"pascal": {"day": 5, "month": 50}},
                "groups": {"staff": {"month": 20, "per_member": True}},
                "agents": {"research": {"day": 2}},
                "triggers": {"morning": {"month": 3}},
                "image_prices": {"openai": {"high": 0.2}},
            }
        }
    )
    budgets = config.budgets
    assert budgets.users["pascal"].month == 50 and budgets.users["pascal"].day == 5
    assert budgets.groups["staff"].per_member
    assert budgets.agents["research"].month is None
    assert budgets.warn_at == 0.9


@pytest.mark.parametrize(
    "budgets",
    [
        {"users": {"pascal": {"week": 5}}},  # an unknown period
        {"users": {"pascal": {"day": -1}}},
        {"users": {"pascal": {"day": 1, "per_member": True}}},  # only for groups
        {"warn_at": 1.5},
        {"limits": {}},
    ],
)
def test_a_wrong_budget_is_refused(budgets: dict[str, object]) -> None:
    with pytest.raises(ValidationError):
        AppConfig.model_validate({"budgets": budgets})


def test_without_budgets_nothing_is_limited() -> None:
    budgets = AppConfig().budgets
    assert (budgets.users, budgets.groups, budgets.agents, budgets.triggers) == ({}, {}, {}, {})
