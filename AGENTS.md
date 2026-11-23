# AGENTS.md

Instructions for AI coding agents (Claude Code, OpenAI Codex, GitHub Copilot) working in
this repository. Humans should start with the [README](README.md).

## Project

This is a multi-agent insurance claims triage service. It runs Microsoft Agent Framework 1.0
(Python) on Microsoft Foundry and is hosted on Azure Container Apps. A `gpt-4o`
coordinator hands off to three `gpt-4o-mini` specialists (fraud, estimation, validation).
Each specialist has exactly one tool.

## Commands

```bash
make install     # uv sync (dev deps included)
make lint        # ruff check + ruff format --check
make typecheck   # mypy (strict)
make test        # pytest; must pass with no network or Azure credentials
make serve       # local API on :8000
```

Run `make lint test` before you call a change done.

## Rules

- **Only `src/claims_triage/framework.py` imports `agent_framework`.** The framework API
  moved between preview and 1.x, and the adapter absorbs that churn. Never import the
  framework anywhere else. `tests/test_workflow_wiring.py` must keep passing.
- **Business rules belong in `decision.py`, not in prompts.** Prompts can describe the
  policy. Thresholds and overrides must be enforced in code and covered by
  `tests/test_decision.py`.
- **One tool per specialist.** A tool is an `async` function with `Annotated[..., Field(description=...)]`
  parameters and a docstring that explains the return shape. The LLM reads all of these.
  Route HTTP through `tools/_http.request_json` so tests can mock it.
- **No secrets or keys.** Authenticate with `DefaultAzureCredential`. Never add API keys or
  connection strings to code or Bicep outputs. The App Insights connection string is not a
  secret.
- **Keep the claim schema in sync.** `models.Claim` and `schemas/claim.schema.json` must
  match. A test enforces this.
- **Tests stay offline.** Use `httpx.MockTransport` for tools and monkeypatch
  `triage_claim` for API tests.
- **Watch the token cost.** Every handoff re-sends the conversation history (see
  `docs/cost-and-tokens.md`). Don't add agents or turns without a reason.

## Layout

See the README's "Repository layout". Infrastructure lives in `infra/main.bicep`. If you
add an environment variable, update `config.Settings`, `.env.example` and the container
`env` in Bicep together.

## Commits & PRs

Use [Conventional Commits](https://www.conventionalcommits.org/) (`feat:`, `fix:`,
`docs:`, `chore:`). Keep each PR focused, fill in the PR template, and update
`CHANGELOG.md` under *Unreleased*.
