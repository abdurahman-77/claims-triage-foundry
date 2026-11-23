"""Builds the real agents and handoff workflow against the installed Agent Framework.

No model is called: this guards against framework API drift in ``framework.py``.
"""

from claims_triage import framework
from claims_triage.agents import build_agents
from claims_triage.config import Settings
from claims_triage.workflow import _make_termination

SETTINGS = Settings(
    foundry_project_endpoint="https://example.services.ai.azure.com/api/projects/test"
)


def test_agents_are_bound_to_one_tool_each() -> None:
    agents = build_agents(SETTINGS)
    assert agents.coordinator.name == "coordinator"
    assert [a.name for a in agents.specialists] == [
        "validation_agent",
        "fraud_agent",
        "estimation_agent",
    ]
    for specialist in agents.specialists:
        assert len(specialist.default_options["tools"]) == 1


def test_handoff_workflow_builds() -> None:
    agents = build_agents(SETTINGS)
    workflow = framework.build_handoff_workflow(
        coordinator=agents.coordinator,
        specialists=agents.specialists,
        termination=_make_termination(SETTINGS.max_turns),
    )
    assert workflow.name == "claims_triage"
