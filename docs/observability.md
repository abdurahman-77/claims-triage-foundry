# Observability

`telemetry.configure_telemetry` calls `configure_azure_monitor()` from
`azure-monitor-opentelemetry` and then turns on Agent Framework's built-in instrumentation.
With both in place, one claim produces a single end-to-end trace:

```
POST /claims/triage                      (FastAPI, auto-instrumented)
└─ claims_triage.run                     (custom span: claim.id, claim.decision, token totals)
   ├─ invoke_agent coordinator           (Agent Framework, gen_ai.* attributes)
   │  └─ chat gpt-4o
   ├─ invoke_agent validation_agent
   │  ├─ chat gpt-4o-mini
   │  └─ execute_tool verify_policy_coverage
   │     └─ GET policy-api/...           (httpx, auto-instrumented)
   ├─ invoke_agent fraud_agent ...
   └─ invoke_agent estimation_agent ...
```

Prompt and response content is **not** recorded (`enable_sensitive_data=False`), because
claim descriptions may contain personal data.

## Useful KQL

Decisions by outcome:

```kusto
dependencies
| where name == "claims_triage.run"
| summarize count() by tostring(customDimensions["claim.decision"]), bin(timestamp, 1h)
```

Tokens per claim:

```kusto
dependencies
| where name == "claims_triage.run"
| extend input = toint(customDimensions["gen_ai.usage.input_tokens"]),
         output = toint(customDimensions["gen_ai.usage.output_tokens"])
| summarize avg(input + output), percentile(input + output, 95) by bin(timestamp, 1d)
```

Specialist tool failures:

```kusto
dependencies
| where name startswith "execute_tool" and success == false
| summarize count() by name, resultCode
```

How often each guardrail overrides the LLM:

```kusto
dependencies
| where name == "claims_triage.run"
| mv-expand rule = split(tostring(customDimensions["claim.guardrails"]), ",")
| where isnotempty(rule)
| summarize count() by tostring(rule)
```

## Suggested alerts

| Signal | Condition |
| --- | --- |
| Triage failures | `requests` where url ends `/claims/triage` and resultCode 502 > 5 in 5 min |
| Latency | p95 duration of `claims_triage.run` > 30 s |
| 429s from Foundry | `dependencies` to `*.services.ai.azure.com` with resultCode 429 > 0 |
| Token drift | Daily average tokens per claim more than 1.5x the 7-day baseline |
