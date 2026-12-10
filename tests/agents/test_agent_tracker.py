from aios.agents.agent_tracker import AgentTracker


async def test_a_subagent_is_named_by_its_start_hook() -> None:
    tracker = AgentTracker(offered=["calendar"])
    hook = tracker.hooks()["SubagentStart"][0].hooks[0]
    assert tracker.name_of(None) == "orchestrator"
    assert tracker.name_of("a1") is None
    await hook({"agent_id": "a1", "agent_type": "calendar"}, None, {"signal": None})
    assert tracker.name_of("a1") == "calendar"


def test_the_main_thread_is_the_chosen_agent() -> None:
    assert AgentTracker("calendar").name_of(None) == "calendar"


async def test_only_an_agent_the_turn_offered_can_be_named() -> None:
    tracker = AgentTracker(offered=["calendar"])
    hook = tracker.hooks()["SubagentStart"][0].hooks[0]
    await hook({"agent_id": "a1", "agent_type": "ai-os-configurator"}, None, {"signal": None})
    assert tracker.name_of("a1") is None
    # A runner's turn offers none, so nothing it reports is named.
    runner = AgentTracker("calendar")
    hook = runner.hooks()["SubagentStart"][0].hooks[0]
    await hook({"agent_id": "a2", "agent_type": "calendar"}, None, {"signal": None})
    assert runner.name_of("a2") is None
    # An id keeps the name it was first given.
    await tracker.hooks()["SubagentStart"][0].hooks[0](
        {"agent_id": "a3", "agent_type": "calendar"}, None, {"signal": None}
    )
    await tracker.hooks()["SubagentStart"][0].hooks[0](
        {"agent_id": "a3", "agent_type": "other"}, None, {"signal": None}
    )
    assert tracker.name_of("a3") == "calendar"
