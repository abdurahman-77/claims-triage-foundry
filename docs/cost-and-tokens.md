# Cost & tokens

## Why multi-agent costs about 4.2x

Our reference figure is that this handoff workflow uses **about 4.2x the tokens** of a
single-agent prototype doing the same triage. The cause is structural. Each handoff passes
the full conversation to the next agent, and each agent turn re-sends it to the model:

```
turn 1  coordinator  [system + claim]
turn 2  validation   [system + claim + coord msg]
turn 3  coordinator  [system + claim + coord + validation result]
turn 4  fraud        [ ... everything so far ... ]
...
```

Input tokens therefore grow roughly quadratically with the number of turns. Output tokens
stay small. A single agent with three tools sends the history once per tool call, and its
context is much shorter.

The 4.2x ratio is a starting assumption, not a guarantee. Measure your own figure with the
"Tokens per claim" KQL in [observability.md](observability.md). `TriageResult.usage` also
reports per-request totals.

## Is it worth it?

You pay the extra tokens in return for:

- **Cheaper tokens.** Most turns run on gpt-4o-mini, so the cost multiplier is well below
  4.2x even though the token multiplier is 4.2x.
- **Isolation.** Each specialist has one tool and a short prompt, so it can be tested,
  traced and changed without side effects on the others.
- **Routing.** The coordinator can skip specialists when they're not needed.

## Levers to reduce tokens

| Lever | Where | Effect |
| --- | --- | --- |
| Skip estimation when the policy is invalid | `prompts.COORDINATOR` | Saves 2 turns on rejected claims |
| Keep specialist replies to compact JSON | `prompts.*` | Smaller history for every later turn |
| Lower `MAX_TURNS` | `.env` / Bicep | Caps runaway loops |
| Prompt caching | Automatic on Azure OpenAI for prompts ≥1024 tokens | Repeated prefixes billed at a discount |
| Trim descriptions | API layer | `description` is re-sent on every turn |
| Run independent specialists concurrently | Swap handoff for a concurrent orchestration of fraud and estimation | Fewer re-sends, lower latency, less flexible routing |
