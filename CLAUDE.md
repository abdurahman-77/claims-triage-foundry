# CLAUDE.md

@AGENTS.md

## Claude Code specifics

- The project skill at `.claude/skills/foundry-claims-triage/SKILL.md` covers Foundry and
  Agent Framework context. It loads automatically when the task touches agents,
  infrastructure or deployment.
- Prefer `uv run <cmd>` over a bare `python`, so the project venv is used.
- Don't run `make deploy` or any `az` command that changes resources unless the user asks.
