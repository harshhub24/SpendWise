from datetime import date, datetime

from sqlalchemy import Column, Date, DateTime, Float, ForeignKey, Integer, String, func

from database import Base


class Expense(Base):
    __tablename__ = "expenses"

    id = Column(Integer, primary_key=True, index=True)
    title = Column(String(200), nullable=False)
    amount = Column(Float, nullable=False)
    category = Column(String(40), nullable=False, default="Other")
    payment_mode = Column(String(40), nullable=False, default="UPI")
    notes = Column(String(1000), nullable=True)
    date = Column(Date, nullable=False, default=date.today, index=True)
    created_at = Column(DateTime, nullable=False, server_default=func.now())


class BudgetSettings(Base):
    __tablename__ = "settings"

    id = Column(Integer, primary_key=True, index=True)
    monthly_budget = Column(Float, nullable=False, default=20000.0)


class User(Base):
    """Single-owner login. Created exactly once via the first-run setup flow."""

    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    username = Column(String(24), nullable=False, unique=True, index=True)
    password_hash = Column(String(256), nullable=False)
    created_at = Column(DateTime, nullable=False, server_default=func.now())


class AuthSession(Base):
    """Server-side session. The cookie stores the raw token; only its SHA-256
    hash is persisted, so a database leak does not expose usable sessions."""

    __tablename__ = "auth_sessions"

    id = Column(String(64), primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    created_at = Column(DateTime, nullable=False, server_default=func.now())
    expires_at = Column(DateTime, nullable=False, index=True)
