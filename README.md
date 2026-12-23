# Expense Tracker API

A small REST service with no AI dependency: FastAPI, PostgreSQL, Docker.
Currency conversion uses the free Frankfurter API.

**Live URL:** _add after deploying_

## Run with Docker

    docker compose up --build

Open http://localhost:8000/docs

## Test and check

    python -m venv .venv
    source .venv/bin/activate        # Windows: .venv\Scripts\activate
    pip install -r requirements-dev.txt
    pytest
    ruff check .
    mypy app

Tests use SQLite and a fake exchange API, so they need no database or internet.

## Configuration

See `.env.example`. Variables: `DATABASE_URL`, `EXCHANGE_API_URL`,
`EXCHANGE_TIMEOUT_SECONDS`, `LOG_LEVEL`.

## Endpoints

| Method | Path | Purpose |
|---|---|---|
| GET | /health | app and database check |
| POST | /expenses | create |
| GET | /expenses?category=&limit=&offset= | list |
| GET | /expenses/{id} | read one |
| PUT | /expenses/{id} | replace |
| DELETE | /expenses/{id} | delete |
| GET | /expenses/{id}/convert?to=INR | convert amount |

## Example

    curl -X POST http://localhost:8000/expenses \
      -H "Content-Type: application/json" \
      -d '{"description":"Lunch","category":"food","amount":"10","currency":"USD","spent_on":"2026-12-23"}'

## Errors

| Status | Meaning |
|---|---|
| 404 | expense not found |
| 422 | invalid input or unsupported currency |
| 500 | unexpected server error |
| 502 | exchange API failed |
| 503 | database unreachable |
| 504 | exchange API timed out |

## Known limits

No authentication (anyone with the URL can edit data) and no schema migrations.
