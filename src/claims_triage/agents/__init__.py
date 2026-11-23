"""Agent definitions: one gpt-4o coordinator and three gpt-4o-mini specialists."""

from dataclasses import dataclass
from typing import Any

from claims_triage import framework
from claims_triage.agents import prompts
from claims_triage.config import Settings
from claims_triage.tools import check_fraud_score, validate_estimate, verify_policy_coverage


@dataclass(frozen=True)
class TriageAgents:
    coordinator: Any
    fraud: Any
    estimation: Any
    validation: Any

    @property
    def specialists(self) -> list[Any]:
        return [self.validation, self.fraud, self.estimation]


def build_agents(settings: Settings) -> TriageAgents:
    coordinator_client = framework.chat_client(settings, settings.coordinator_deployment)
    specialist_client = framework.chat_client(settings, settings.specialist_deployment)

    return TriageAgents(
        coordinator=framework.make_agent(
            coordinator_client, name="coordinator", instructions=prompts.COORDINATOR
        ),
        fraud=framework.make_agent(
            specialist_client,
            name="fraud_agent",
            instructions=prompts.FRAUD,
            tools=[check_fraud_score],
        ),
        estimation=framework.make_agent(
            specialist_client,
            name="estimation_agent",
            instructions=prompts.ESTIMATION,
            tools=[validate_estimate],
        ),
        validation=framework.make_agent(
            specialist_client,
            name="validation_agent",
            instructions=prompts.VALIDATION,
            tools=[verify_policy_coverage],
        ),
    )
