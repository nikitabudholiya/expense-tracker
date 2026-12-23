# Expense Tracker API

A small REST service with no AI dependency: FastAPI, PostgreSQL, Docker.
Currency conversion uses the free Frankfurter API.

**[Live demo](https://expense-tracker-l54k.onrender.com)** · **[API docs](https://expense-tracker-l54k.onrender.com/docs)** (first load can take a minute)

![Screenshot]<img width="1455" height="766" alt="Screenshot 2026-12-23 at 1 47 08 PM" src="https://github.com/user-attachments/assets/898f7efd-05ce-402c-83e0-fb966b2b2a62" />


FastAPI · PostgreSQL · Docker · 17 tests · built with a coding agent ([where it went wrong](AI_FAILURE.md))

## Run with Docker

    docker compose up --build

Open http://localhost:8000 for the web page, or http://localhost:8000/docs for the API.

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
| GET | / | web page |
| GET | /health | app and database check |
| POST | /expenses | create |
| GET | /expenses?category=&limit=&offset= | list |
| GET | /expenses/{id} | read one |
| PUT | /expenses/{id} | replace |
| DELETE | /expenses/{id} | delete |
| GET | /expenses/{id}/convert?to=INR | convert amount |

## Privacy

Every `/expenses` call needs an `X-API-Key` header: private random text, 16+ characters.
You only see expenses created with your key. The web page generates one and keeps it in
your browser. In `/docs`, click **Authorize**.

## Example

    curl -X POST http://localhost:8000/expenses \
      -H "X-API-Key: my-private-key-123456" \
      -H "Content-Type: application/json" \
      -d '{"description":"Lunch","category":"food","amount":"10","currency":"USD","spent_on":"2026-12-23"}'

## Errors

| Status | Meaning |
|---|---|
| 401 | missing or short API key |
| 404 | expense not found |
| 422 | invalid input or unsupported currency |
| 500 | unexpected server error |
| 502 | exchange API failed |
| 503 | database unreachable |
| 504 | exchange API timed out |

## Known limits

No accounts or password recovery: clearing browser data loses your key. No rate limiting
and no migration tool.
