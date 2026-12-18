import re
from datetime import date as DateType, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

Category = Literal[
    "Food", "Travel", "Bills", "Shopping", "Entertainment", "Health", "Other"
]
PaymentMode = Literal["UPI", "Cash", "Card", "NetBanking"]


def _normalize_username(value: str) -> str:
    cleaned = value.strip().lower()
    if not re.fullmatch(r"[a-z0-9][a-z0-9._-]{2,23}", cleaned):
        raise ValueError(
            "Username must be 3-24 characters: letters, numbers, dot, dash or underscore."
        )
    return cleaned


class ExpenseInput(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    amount: float = Field(gt=0, le=100_000_000)
    category: Category = "Other"
    payment_mode: PaymentMode = "UPI"
    date: DateType = Field(default_factory=DateType.today)
    notes: str | None = Field(default=None, max_length=1000)


class ExpenseCreate(ExpenseInput):
    pass


class ExpenseUpdate(ExpenseInput):
    pass


class ExpenseRead(ExpenseInput):
    model_config = ConfigDict(from_attributes=True)

    id: int
    created_at: datetime


class ParseRequest(BaseModel):
    text: str = Field(min_length=1, max_length=1000)


class BudgetUpdate(BaseModel):
    monthly_budget: float = Field(gt=0, le=1_000_000_000)


class BudgetRead(BaseModel):
    monthly_budget: float


class CategoryTotal(BaseModel):
    name: str
    amount: float
    percentage: float


class DailyPoint(BaseModel):
    date: str
    amount: float


class SummaryRead(BaseModel):
    month: str
    total_spent: float
    monthly_budget: float
    remaining_budget: float
    daily_average: float
    prev_month_total: float
    month_change_pct: float | None
    highest_category: CategoryTotal | None
    category_breakdown: dict[str, float]
    daily_totals: list[DailyPoint]


# --- Authentication ---


class AuthSetup(BaseModel):
    username: str
    password: str = Field(min_length=8, max_length=128)

    @field_validator("username")
    @classmethod
    def check_username(cls, value: str) -> str:
        return _normalize_username(value)


class AuthLogin(AuthSetup):
    pass


class AuthStatus(BaseModel):
    setup_done: bool
    authenticated: bool
    username: str | None = None
    # Returned only by setup/login for split-hosting clients (GitHub Pages +
    # Render), which store it and send it as an Authorization: Bearer header.
    token: str | None = None


class CredentialsUpdate(BaseModel):
    current_password: str
    username: str | None = None
    new_password: str | None = Field(default=None, min_length=8, max_length=128)

    @field_validator("username")
    @classmethod
    def check_username(cls, value: str | None) -> str | None:
        if value is None:
            return value
        return _normalize_username(value)
