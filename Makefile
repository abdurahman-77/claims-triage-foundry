.PHONY: install lint format typecheck test serve docker deploy bicep

install:
	uv sync

lint:
	uv run ruff check .
	uv run ruff format --check .

format:
	uv run ruff check --fix .
	uv run ruff format .

typecheck:
	uv run mypy src

test:
	uv run pytest -q

serve:
	uv run claims-triage serve --port 8000

docker:
	docker build -t claims-triage:local .

bicep:
	az bicep build --file infra/main.bicep --stdout > /dev/null

deploy:
	./infra/scripts/deploy.sh
