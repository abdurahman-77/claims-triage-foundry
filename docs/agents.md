# Agents & tools

| Agent | Model | Tool | External system | Returns to coordinator |
| --- | --- | --- | --- | --- |
| `coordinator` | gpt-4o | handoff tools (generated) | none | `FINAL_DECISION {decision, rationale, fraud_score, approved_estimate_gbp, policy_valid}` |
| `validation_agent` | gpt-4o-mini | `verify_policy_coverage(policy_number, incident_date)` | Policy admin `GET /v1/policies/{n}/coverage?date=` | `{policy_valid, cover_type, excess_gbp, exclusions}` |
| `fraud_agent` | gpt-4o-mini | `check_fraud_score(claim fields)` | Fraud scoring `POST /v1/score` | `{fraud_score, signals}` |
| `estimation_agent` | gpt-4o-mini | `validate_estimate(claim_id, description, estimate_gbp)` | Estimation `POST /v1/estimates/validate` | `{benchmark_gbp, variance_pct, recommended_gbp}` |

Prompts live in [`agents/prompts.py`](../src/claims_triage/agents/prompts.py). Each
specialist is told to call its tool exactly once and never to invent values when a tool
fails. It returns `null` plus an `error` field instead, and the guardrails turn missing
evidence into `refer`.

## Tool contract

Agent Framework builds the JSON schema the model sees from these parts of the function:

- **Parameter types and `Annotated[..., Field(description=...)]`**, which become the argument schema
- **The docstring**, which becomes the tool description. Document the return shape there.

```python
async def check_fraud_score(
    claim_id: Annotated[str, Field(description="Claim identifier, e.g. CLM-000123")],
    ...
) -> dict[str, Any]:
    """Score a claim for fraud risk using the fraud scoring service. ..."""
```

Tools must:

1. Be `async` and make their HTTP calls through `tools/_http.request_json`. That function
   handles timeouts, the optional Entra bearer token (`EXTERNAL_API_SCOPE`) and test mocking.
2. Raise on HTTP errors. The framework returns the error to the model as the tool result,
   and the prompt tells the model how to report it.
3. Return JSON-serialisable dicts.

## Adding a specialist

1. Add the tool in `src/claims_triage/tools/<name>.py` and export it from `tools/__init__.py`.
2. Add the prompt in `agents/prompts.py`, and update `COORDINATOR` to say when to route to the new agent.
3. Register the agent in `agents/build_agents` and in the `specialists` property.
4. If its output affects the decision, add the field to `CoordinatorVerdict` and the rule
   to `decision.apply_guardrails`, with tests.
5. Re-check the token budget. Each extra specialist adds at least two more re-sends of the
   whole conversation (see [cost-and-tokens.md](cost-and-tokens.md)).
