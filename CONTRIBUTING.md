# Contributing

Thanks for helping out. This project follows the conventions in [AGENTS.md](AGENTS.md),
which apply to humans and AI coding agents alike.

## Development setup

```bash
make install
cp .env.example .env
make lint typecheck test
```

## Workflow

1. Branch from `main`: `feat/<short-name>`, `fix/<short-name>` or `docs/<short-name>`.
2. Write tests first for anything in `decision.py`, `models.py` or `tools/`.
3. Keep commits small and use [Conventional Commits](https://www.conventionalcommits.org/).
4. Add an entry to `CHANGELOG.md` under **Unreleased**.
5. Open a PR using the template. CI must pass.

## Coding standards

- Python 3.11, fully typed (`mypy --strict` on `src/`)
- `ruff` for linting and formatting (line length 100)
- Tests never touch the network or Azure
- Only `framework.py` imports `agent_framework`
