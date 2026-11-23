"""Runs one claim through the coordinator -> specialists handoff workflow."""

import logging
from typing import Any

from opentelemetry import trace

from claims_triage import framework
from claims_triage.agents import build_agents
from claims_triage.agents.prompts import FINAL_MARKER
from claims_triage.config import Settings
from claims_triage.decision import apply_guardrails, parse_verdict
from claims_triage.models import Claim, TokenUsage, TriageResult

logger = logging.getLogger(__name__)
tracer = trace.get_tracer(__name__)


def _text(message: Any) -> str:
    return str(getattr(message, "text", "") or "")


def _author(message: Any) -> str:
    return str(getattr(message, "author_name", "") or "")


def _make_termination(max_turns: int) -> Any:
    def should_stop(conversation: list[Any]) -> bool:
        if len(conversation) >= max_turns * 4:
            return True
        last = conversation[-1] if conversation else None
        return last is not None and FINAL_MARKER in _text(last)

    return should_stop


def _collect_messages(responses: list[Any]) -> list[Any]:
    """Flatten the per-agent ``AgentResponse`` outputs into one ordered list of messages."""
    messages: list[Any] = []
    for response in responses:
        messages.extend(getattr(response, "messages", None) or [response])
    return messages


def _collect_usage(responses: list[Any]) -> TokenUsage:
    """Sum token usage across every agent turn in the run.

    Each ``AgentResponse`` carries ``usage_details`` (a dict with ``input_token_count`` /
    ``output_token_count``). Summed across turns, this is where the ~4.2x handoff
    overhead shows up.
    """
    usage = TokenUsage()
    for response in responses:
        details = getattr(response, "usage_details", None)
        if details:
            usage.input_tokens += int(details.get("input_token_count") or 0)
            usage.output_tokens += int(details.get("output_token_count") or 0)
    return usage


def _final_verdict_text(messages: list[Any]) -> str:
    for message in reversed(messages):
        text = _text(message)
        if FINAL_MARKER in text:
            return text.split(FINAL_MARKER, 1)[1]
    raise ValueError("workflow ended without a coordinator FINAL_DECISION")


async def triage_claim(
    claim: Claim, settings: Settings, checkpoint_storage: Any | None = None
) -> TriageResult:
    # Workflows hold run state, so build a fresh one per claim. Agents/clients are cheap.
    agents = build_agents(settings)
    workflow = framework.build_handoff_workflow(
        coordinator=agents.coordinator,
        specialists=agents.specialists,
        termination=_make_termination(settings.max_turns),
        checkpoint_storage=checkpoint_storage,
    )

    with tracer.start_as_current_span("claims_triage.run") as span:
        span.set_attribute("claim.id", claim.claim_id)
        span.set_attribute("claim.estimate_gbp", claim.estimate_gbp)

        result = await workflow.run(f"Triage this claim:\n{claim.model_dump_json()}")
        # Handoff workflows emit each agent's AgentResponse as an output, in conversation order.
        responses = result.get_outputs()
        messages = _collect_messages(responses)
        usage = _collect_usage(responses)
        verdict = parse_verdict(_final_verdict_text(messages))
        triage = apply_guardrails(claim, verdict, settings, usage)

        span.set_attribute("claim.decision", triage.decision.value)
        span.set_attribute("claim.guardrails", ",".join(triage.guardrails_applied))
        span.set_attribute("gen_ai.usage.input_tokens", usage.input_tokens)
        span.set_attribute("gen_ai.usage.output_tokens", usage.output_tokens)
        logger.info(
            "claim triaged",
            extra={
                "claim_id": claim.claim_id,
                "decision": triage.decision.value,
                "agents": sorted({_author(m) for m in messages if _author(m)}),
            },
        )
        return triage
