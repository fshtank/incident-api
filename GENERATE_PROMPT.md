# Generate 'incident-api' prompt

Read SPEC.md in this directory and implement the incident_api project according to the specification.

Set up pyproject.toml with the src/incident_api layout, console script incident-api, and runtime/test dependencies (psycopg[binary], pydantic, fastapi, uvicorn, httpx, pytest, pytest-asyncio).

Run uv sync to generate uv.lock.

Implement config.py, db.py, models.py, llm.py, service.py, api.py, and cli.py.

Create the tests/ suite covering database idempotency, transactions, state-machine transitions, LLM triage/fallback, and FastAPI endpoints.

Run uv run pytest to verify everything passes cleanly.
