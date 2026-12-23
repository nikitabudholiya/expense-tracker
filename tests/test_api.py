import asyncio
from collections.abc import Iterator

import httpx
import pytest
from fastapi.testclient import TestClient

from app.db import engine
from app.main import app
from app.models import Base
from app.rates import get_client

EXPENSE = {
    "description": "Lunch",
    "category": "food",
    "amount": "10.00",
    "currency": "usd",
    "spent_on": "2026-12-23",
}


async def reset_db() -> None:
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)
    await engine.dispose()


@pytest.fixture
def client() -> Iterator[TestClient]:
    asyncio.run(reset_db())
    with TestClient(app, headers={"X-API-Key": "test-key-000000000000"}) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def fake_rates(handler) -> None:  # type: ignore[no-untyped-def]
    """Replace the real exchange API so tests never touch the internet."""

    async def override():  # type: ignore[no-untyped-def]
        transport = httpx.MockTransport(handler)
        async with httpx.AsyncClient(transport=transport, base_url="http://fake") as c:
            yield c

    app.dependency_overrides[get_client] = override


def test_crud(client: TestClient) -> None:
    created = client.post("/expenses", json=EXPENSE)
    assert created.status_code == 201
    assert created.json()["currency"] == "USD"
    url = f"/expenses/{created.json()['id']}"
    assert client.get(url).status_code == 200
    updated = client.put(url, json={**EXPENSE, "amount": "12.50"})
    assert updated.json()["amount"] == "12.50"
    assert len(client.get("/expenses?category=food").json()) == 1
    assert client.delete(url).status_code == 204
    assert client.get(url).status_code == 404


@pytest.mark.parametrize(
    "change",
    [{"amount": "-1"}, {"amount": "1.999"}, {"currency": "RUPEE"}, {"description": "  "}],
)
def test_validation(client: TestClient, change: dict[str, str]) -> None:
    assert client.post("/expenses", json={**EXPENSE, **change}).status_code == 422


def test_convert(client: TestClient) -> None:
    fake_rates(lambda request: httpx.Response(200, json={"rates": {"INR": 80.5}}))
    client.post("/expenses", json=EXPENSE)
    body = client.get("/expenses/1/convert?to=inr").json()
    assert body["converted_amount"] == "805.00"


def timeout(request: httpx.Request) -> httpx.Response:
    raise httpx.ReadTimeout("slow", request=request)


@pytest.mark.parametrize(
    "handler,expected",
    [
        (timeout, 504),
        (lambda r: httpx.Response(500), 502),
        (lambda r: httpx.Response(200, text="not json"), 502),
        (lambda r: httpx.Response(404), 422),
    ],
)
def test_exchange_failures(client: TestClient, handler, expected: int) -> None:  # type: ignore[no-untyped-def]
    fake_rates(handler)
    client.post("/expenses", json=EXPENSE)
    assert client.get("/expenses/1/convert?to=INR").status_code == expected


@pytest.mark.parametrize(
    "path",
    ["/expenses/99999999999", "/expenses?offset=99999999999999999999", "/expenses?category=%00"],
)
def test_out_of_range_input_is_rejected(client: TestClient, path: str) -> None:
    assert client.get(path).status_code == 422


def test_nul_byte_is_rejected(client: TestClient) -> None:
    response = client.post("/expenses", json={**EXPENSE, "description": "a\x00b"})
    assert response.status_code == 422


def test_users_cannot_see_each_others_expenses(client: TestClient) -> None:
    client.post("/expenses", json=EXPENSE)
    other = {"X-API-Key": "another-key-111111111111"}
    assert client.get("/expenses", headers=other).json() == []
    assert client.get("/expenses/1", headers=other).status_code == 404
    assert client.put("/expenses/1", headers=other, json=EXPENSE).status_code == 404
    assert client.delete("/expenses/1", headers=other).status_code == 404
    assert client.get("/expenses/1").status_code == 200


def test_key_is_required(client: TestClient) -> None:
    assert client.get("/expenses", headers={"X-API-Key": ""}).status_code == 401
    assert client.get("/expenses", headers={"X-API-Key": "short"}).status_code == 401


def test_home_page(client: TestClient) -> None:
    assert "Expense Tracker" in client.get("/").text
