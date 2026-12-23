"""Client for the external exchange-rate API (Frankfurter, no key needed)."""
import logging
from collections.abc import AsyncIterator
from decimal import Decimal, InvalidOperation

import httpx

from app.config import settings

logger = logging.getLogger(__name__)


class RateError(Exception):
    def __init__(self, status_code: int, detail: str) -> None:
        self.status_code = status_code
        self.detail = detail


async def get_rate(base: str, target: str, client: httpx.AsyncClient) -> Decimal:
    if base == target:
        return Decimal(1)
    try:
        response = await client.get("/latest", params={"base": base, "symbols": target})
        if response.status_code in (404, 422):
            raise RateError(422, f"Unsupported currency: {base} or {target}")
        response.raise_for_status()
        return Decimal(str(response.json()["rates"][target]))
    except httpx.TimeoutException as exc:
        logger.warning("Exchange API timed out")
        raise RateError(504, "Exchange rate service timed out") from exc
    except httpx.HTTPError as exc:
        logger.warning("Exchange API failed: %s", exc)
        raise RateError(502, "Exchange rate service unavailable") from exc
    except (KeyError, TypeError, ValueError, InvalidOperation) as exc:
        logger.warning("Exchange API sent an unexpected body")
        raise RateError(502, "Invalid response from exchange rate service") from exc


async def get_client() -> AsyncIterator[httpx.AsyncClient]:
    async with httpx.AsyncClient(
        base_url=settings.exchange_api_url, timeout=settings.exchange_timeout_seconds
    ) as client:
        yield client
