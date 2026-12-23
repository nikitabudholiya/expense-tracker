"""Request and response shapes. FastAPI validates against these automatically."""
from datetime import date, datetime
from decimal import Decimal
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator

Currency = Annotated[str, StringConstraints(to_upper=True, pattern=r"^[A-Za-z]{3}$")]


class ExpenseIn(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    description: str = Field(min_length=1, max_length=200)
    category: str = Field(min_length=1, max_length=50)
    amount: Decimal = Field(gt=0, max_digits=12, decimal_places=2)
    currency: Currency
    spent_on: date

    @field_validator("description", "category")
    @classmethod
    def no_nul_bytes(cls, value: str) -> str:
        # PostgreSQL text columns cannot store \x00 (SQLite can, so tests missed it).
        if "\x00" in value:
            raise ValueError("must not contain NUL characters")
        return value


class ExpenseOut(ExpenseIn):
    model_config = ConfigDict(from_attributes=True, extra="ignore")

    id: int
    created_at: datetime


class ConversionOut(BaseModel):
    expense_id: int
    original_amount: Decimal
    original_currency: str
    target_currency: str
    rate: Decimal
    converted_amount: Decimal
