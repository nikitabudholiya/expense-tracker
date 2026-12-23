"""The API: routes and error handling."""
import hashlib
import logging
import time
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path as FilePath
from typing import Annotated

import httpx
from fastapi import Depends, FastAPI, HTTPException, Path, Query, Request, Response, Security
from fastapi.responses import FileResponse, JSONResponse
from fastapi.security import APIKeyHeader
from sqlalchemy import Connection, inspect, select, text
from sqlalchemy.exc import InterfaceError, OperationalError
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.db import engine, get_session
from app.models import Base, Expense
from app.rates import RateError, get_client, get_rate
from app.schemas import ConversionOut, ExpenseIn, ExpenseOut

LOG_FORMAT = "%(asctime)s %(levelname)s %(name)s %(message)s"
logging.basicConfig(level=settings.log_level, format=LOG_FORMAT)
logger = logging.getLogger("app")


def add_owner_column(conn: Connection) -> None:
    """create_all never alters an existing table, so upgrade older databases here."""
    if "owner" not in {column["name"] for column in inspect(conn).get_columns("expenses")}:
        conn.execute(text("ALTER TABLE expenses ADD COLUMN owner VARCHAR(64) NOT NULL DEFAULT ''"))
        conn.execute(text("CREATE INDEX ix_expenses_owner ON expenses (owner)"))


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        await conn.run_sync(add_owner_column)
    logger.info("Database ready")
    yield
    await engine.dispose()


app = FastAPI(title="Expense Tracker", version="1.0.0", lifespan=lifespan)

Session = Annotated[AsyncSession, Depends(get_session)]
Client = Annotated[httpx.AsyncClient, Depends(get_client)]


@app.middleware("http")
async def log_requests(
    request: Request, call_next: Callable[[Request], Awaitable[Response]]
) -> Response:
    start = time.perf_counter()
    try:
        response = await call_next(request)
    except (OperationalError, InterfaceError, OSError):
        logger.exception("Database error on %s %s", request.method, request.url.path)
        response = JSONResponse({"detail": "Database unavailable"}, status_code=503)
    except Exception:
        logger.exception("Unhandled error on %s %s", request.method, request.url.path)
        response = JSONResponse({"detail": "Internal server error"}, status_code=500)
    ms = (time.perf_counter() - start) * 1000
    logger.info("%s %s -> %s %.1fms", request.method, request.url.path, response.status_code, ms)
    return response


@app.exception_handler(RateError)
async def rate_error_handler(_: Request, exc: RateError) -> JSONResponse:
    return JSONResponse({"detail": exc.detail}, status_code=exc.status_code)


api_key = APIKeyHeader(name="X-API-Key", description="Any private random text, 16+ characters")


def current_owner(key: Annotated[str, Security(api_key)]) -> str:
    if not 16 <= len(key) <= 128:
        raise HTTPException(401, "X-API-Key must be 16 to 128 characters")
    return hashlib.sha256(key.encode()).hexdigest()


Owner = Annotated[str, Depends(current_owner)]


# Largest value a PostgreSQL INTEGER column can hold.
MAX_INT = 2**31 - 1


async def find_expense(
    expense_id: Annotated[int, Path(ge=1, le=MAX_INT)], session: Session, owner: Owner
) -> Expense:
    expense = await session.get(Expense, expense_id)
    # Someone else's expense looks the same as a missing one.
    if expense is None or expense.owner != owner:
        raise HTTPException(404, "Expense not found")
    return expense


Found = Annotated[Expense, Depends(find_expense)]


@app.get("/", include_in_schema=False)
async def home() -> FileResponse:
    return FileResponse(FilePath(__file__).parent / "static" / "index.html")


@app.get("/health")
async def health(session: Session) -> dict[str, str]:
    await session.execute(text("SELECT 1"))
    return {"status": "ok"}


@app.post("/expenses", response_model=ExpenseOut, status_code=201)
async def create_expense(data: ExpenseIn, session: Session, owner: Owner) -> Expense:
    expense = Expense(**data.model_dump(), owner=owner)
    session.add(expense)
    await session.commit()
    await session.refresh(expense)
    logger.info("Created expense id=%s", expense.id)
    return expense


@app.get("/expenses", response_model=list[ExpenseOut])
async def list_expenses(
    session: Session,
    owner: Owner,
    category: Annotated[str | None, Query(max_length=50, pattern=r"^[^\x00]*$")] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0, le=MAX_INT)] = 0,
) -> list[Expense]:
    query = (
        select(Expense)
        .where(Expense.owner == owner)
        .order_by(Expense.id.desc())
        .limit(limit)
        .offset(offset)
    )
    if category:
        query = query.where(Expense.category == category)
    return list((await session.scalars(query)).all())


@app.get("/expenses/{expense_id}", response_model=ExpenseOut)
async def get_expense(expense: Found) -> Expense:
    return expense


@app.put("/expenses/{expense_id}", response_model=ExpenseOut)
async def update_expense(data: ExpenseIn, expense: Found, session: Session) -> Expense:
    for field, value in data.model_dump().items():
        setattr(expense, field, value)
    await session.commit()
    logger.info("Updated expense id=%s", expense.id)
    return expense


@app.delete("/expenses/{expense_id}", status_code=204)
async def delete_expense(expense: Found, session: Session) -> None:
    await session.delete(expense)
    await session.commit()


@app.get("/expenses/{expense_id}/convert", response_model=ConversionOut)
async def convert_expense(
    expense: Found,
    client: Client,
    to: Annotated[str, Query(pattern=r"^[A-Za-z]{3}$")],
) -> ConversionOut:
    target = to.upper()
    rate = await get_rate(expense.currency, target, client)
    return ConversionOut(
        expense_id=expense.id,
        original_amount=expense.amount,
        original_currency=expense.currency,
        target_currency=target,
        rate=rate,
        converted_amount=(expense.amount * rate).quantize(Decimal("0.01"), ROUND_HALF_UP),
    )
