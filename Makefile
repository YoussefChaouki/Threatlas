.PHONY: ci dev lint test test-mcp test-all type docker-up docker-down langfuse-flush

ci:
	ruff check . && ruff format --check . && mypy -p mirador --strict && pytest tests/ --cov=mirador --cov-fail-under=80 && $(MAKE) test-mcp

dev:
	uvicorn mirador.api.main:app --reload --host 0.0.0.0 --port 8000

lint:
	ruff check . --fix && ruff format .

test:
	pytest tests/ -m "not integration" -v

test-mcp:
	for s in mcp_servers/*/; do (cd $$s && pytest tests -q) || exit 1; done

test-all:
	pytest tests/ -v

type:
	mypy -p mirador --strict

docker-up:
	docker compose up -d

docker-down:
	docker compose down

langfuse-flush:
	python -c "from mirador.observability.langfuse import flush_langfuse; flush_langfuse()"
