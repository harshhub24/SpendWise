import hashlib
import os
import secrets
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException, Query, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from sqlalchemy import func
from sqlalchemy.orm import Session

import models
from database import Base, engine, get_db
from parser import parse_expense_text
from schemas import (
    AuthLogin,
    AuthSetup,
    AuthStatus,
    BudgetRead,
    BudgetUpdate,
    CredentialsUpdate,
    ExpenseCreate,
    ExpenseRead,
    ExpenseUpdate,
    ParseRequest,
    SummaryRead,
)
from security import hash_password, verify_password

Base.metadata.create_all(bind=engine)

app = FastAPI(title="Spendwise API", version="2.1.0")
# Auth works two ways: a session cookie (same-origin hosting, e.g. the backend
# serving the frontend) or a Bearer token in the Authorization header (split
# hosting, e.g. GitHub Pages + Render). Bearer tokens are not ambient
# credentials, so a wildcard CORS origin is safe here.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

SESSION_COOKIE = "spendwise_session"
SESSION_TTL = timedelta(days=30)

# Simple sliding-window brute-force guard for the login endpoint (per client IP).
_login_failures: dict[str, list[datetime]] = {}
LOGIN_WINDOW = timedelta(minutes=5)
LOGIN_MAX_ATTEMPTS = 6


def utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def client_key(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


def login_lock_remaining_seconds(key: str) -> int | None:
    now = utcnow()
    attempts = [t for t in _login_failures.get(key, []) if now - t < LOGIN_WINDOW]
    _login_failures[key] = attempts
    if len(attempts) >= LOGIN_MAX_ATTEMPTS:
        return max(int((attempts[0] + LOGIN_WINDOW - now).total_seconds()), 1)
    return None


def record_login_failure(key: str) -> None:
    _login_failures.setdefault(key, []).append(utcnow())


def clear_login_failures(key: str) -> None:
    _login_failures.pop(key, None)


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def get_session_token(request: Request) -> str | None:
    """Accept the session token from the Authorization header (split hosting)
    or from the auth cookie (same-origin deployments)."""
    header = request.headers.get("authorization")
    if header and header.lower().startswith("bearer "):
        candidate = header[7:].strip()
        if candidate:
            return candidate
    return request.cookies.get(SESSION_COOKIE)


def current_user(request: Request, db: Session) -> models.User | None:
    token = get_session_token(request)
    if not token:
        return None
    row = db.get(models.AuthSession, hash_token(token))
    if row is None:
        return None
    if row.expires_at < utcnow():
        db.delete(row)
        db.commit()
        return None
    user = db.get(models.User, row.user_id)
    if user is None:
        db.delete(row)
        db.commit()
        return None
    request.state.auth_session_id = row.id
    return user


def require_auth(
    request: Request, db: Session = Depends(get_db)
) -> models.User:
    user = current_user(request, db)
    if user is None:
        raise HTTPException(status_code=401, detail="Not authenticated.")
    return user


def start_session(db: Session, user: models.User, request: Request, response: Response) -> str:
    """Create a DB-backed session, set the HttpOnly auth cookie and return the
    raw token so split-hosting clients can use it as a Bearer token."""
    db.query(models.AuthSession).filter(models.AuthSession.expires_at < utcnow()).delete()
    token = secrets.token_urlsafe(32)
    db.add(
        models.AuthSession(
            id=hash_token(token), user_id=user.id, expires_at=utcnow() + SESSION_TTL
        )
    )
    db.commit()
    secure = (
        request.url.scheme == "https"
        or request.headers.get("x-forwarded-proto") == "https"
    )
    response.set_cookie(
        SESSION_COOKIE,
        token,
        max_age=int(SESSION_TTL.total_seconds()),
        path="/",
        httponly=True,
        samesite="lax",
        secure=secure,
    )
    return token


def get_or_create_settings(db: Session) -> models.BudgetSettings:
    settings = db.query(models.BudgetSettings).order_by(models.BudgetSettings.id).first()
    if settings is None:
        settings = models.BudgetSettings(monthly_budget=20000.0)
        db.add(settings)
        db.commit()
        db.refresh(settings)
    return settings


def save_expense(db: Session, values: dict) -> models.Expense:
    expense = models.Expense(**values)
    db.add(expense)
    db.commit()
    db.refresh(expense)
    return expense


# --- Authentication endpoints ---


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/auth/status", response_model=AuthStatus)
def auth_status(request: Request, db: Session = Depends(get_db)):
    user = current_user(request, db)
    return {
        "setup_done": db.query(models.User.id).first() is not None,
        "authenticated": user is not None,
        "username": user.username if user else None,
    }


@app.post("/auth/setup", response_model=AuthStatus, status_code=201)
def auth_setup(payload: AuthSetup, request: Request, response: Response, db: Session = Depends(get_db)):
    """One-time registration. Blocked forever once a user exists."""
    if db.query(models.User.id).first() is not None:
        raise HTTPException(status_code=409, detail="This tracker already has a login. Please sign in.")
    user = models.User(username=payload.username, password_hash=hash_password(payload.password))
    db.add(user)
    db.commit()
    db.refresh(user)
    token = start_session(db, user, request, response)
    return {"setup_done": True, "authenticated": True, "username": user.username, "token": token}


@app.post("/auth/login", response_model=AuthStatus)
def auth_login(payload: AuthLogin, request: Request, response: Response, db: Session = Depends(get_db)):
    key = client_key(request)
    lock_seconds = login_lock_remaining_seconds(key)
    if lock_seconds is not None:
        raise HTTPException(
            status_code=429,
            detail=f"Too many failed attempts. Try again in {lock_seconds}s.",
        )
    user = db.query(models.User).filter(models.User.username == payload.username).first()
    if user is None or not verify_password(payload.password, user.password_hash):
        record_login_failure(key)
        raise HTTPException(status_code=401, detail="Invalid username or password.")
    clear_login_failures(key)
    token = start_session(db, user, request, response)
    return {"setup_done": True, "authenticated": True, "username": user.username, "token": token}


@app.post("/auth/logout")
def auth_logout(request: Request, response: Response, db: Session = Depends(get_db)):
    token = get_session_token(request)
    if token:
        row = db.get(models.AuthSession, hash_token(token))
        if row is not None:
            db.delete(row)
            db.commit()
    response.delete_cookie(SESSION_COOKIE, path="/")
    return {"ok": True}


@app.put("/auth/credentials", response_model=AuthStatus)
def update_credentials(
    payload: CredentialsUpdate,
    request: Request,
    db: Session = Depends(get_db),
    user: models.User = Depends(require_auth),
):
    if not verify_password(payload.current_password, user.password_hash):
        raise HTTPException(status_code=401, detail="Your current password is incorrect.")
    username_changed = payload.username is not None and payload.username != user.username
    password_changed = payload.new_password is not None
    if not username_changed and not password_changed:
        raise HTTPException(status_code=422, detail="Enter a new username or a new password to update.")
    if username_changed:
        user.username = payload.username
    if password_changed:
        user.password_hash = hash_password(payload.new_password)
    db.commit()
    if password_changed:
        # Invalidate every other device after a password change.
        db.query(models.AuthSession).filter(
            models.AuthSession.user_id == user.id,
            models.AuthSession.id != getattr(request.state, "auth_session_id", None),
        ).delete()
        db.commit()
    return {"setup_done": True, "authenticated": True, "username": user.username}


# --- Expense endpoints (all require login) ---


@app.post("/expenses/parse", response_model=ExpenseRead, status_code=201)
def create_parsed_expense(
    payload: ParseRequest,
    db: Session = Depends(get_db),
    _: models.User = Depends(require_auth),
):
    try:
        values = parse_expense_text(payload.text)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return save_expense(db, values)


@app.post("/expenses", response_model=ExpenseRead, status_code=201)
def create_expense(
    payload: ExpenseCreate,
    db: Session = Depends(get_db),
    _: models.User = Depends(require_auth),
):
    return save_expense(db, payload.model_dump())


@app.get("/expenses", response_model=list[ExpenseRead])
def list_expenses(
    category: str | None = None,
    payment_mode: str | None = None,
    search: str | None = None,
    start_date: date | None = None,
    end_date: date | None = None,
    limit: int | None = Query(default=None, ge=1, le=500),
    db: Session = Depends(get_db),
    _: models.User = Depends(require_auth),
):
    query = db.query(models.Expense)
    if category:
        query = query.filter(models.Expense.category == category)
    if payment_mode:
        query = query.filter(models.Expense.payment_mode == payment_mode)
    if search:
        term = f"%{search.strip()}%"
        query = query.filter(
            models.Expense.title.ilike(term) | models.Expense.notes.ilike(term)
        )
    if start_date:
        query = query.filter(models.Expense.date >= start_date)
    if end_date:
        query = query.filter(models.Expense.date <= end_date)
    query = query.order_by(models.Expense.date.desc(), models.Expense.id.desc())
    if limit:
        query = query.limit(limit)
    return query.all()


@app.put("/expenses/{expense_id}", response_model=ExpenseRead)
def update_expense(
    expense_id: int,
    payload: ExpenseUpdate,
    db: Session = Depends(get_db),
    _: models.User = Depends(require_auth),
):
    expense = db.query(models.Expense).filter(models.Expense.id == expense_id).first()
    if expense is None:
        raise HTTPException(status_code=404, detail="Expense not found.")
    for key, value in payload.model_dump().items():
        setattr(expense, key, value)
    db.commit()
    db.refresh(expense)
    return expense


@app.delete("/expenses/{expense_id}")
def delete_expense(
    expense_id: int,
    db: Session = Depends(get_db),
    _: models.User = Depends(require_auth),
):
    expense = db.query(models.Expense).filter(models.Expense.id == expense_id).first()
    if expense is None:
        raise HTTPException(status_code=404, detail="Expense not found.")
    db.delete(expense)
    db.commit()
    return {"message": "Expense deleted."}


# --- Dashboard ---


def month_bounds(year: int, month: int) -> tuple[date, date]:
    start = date(year, month, 1)
    end = date(year + (month == 12), month % 12 + 1, 1) - timedelta(days=1)
    return start, end


@app.get("/summary", response_model=SummaryRead)
def get_summary(
    month: str | None = Query(default=None, pattern=r"^\d{4}-\d{2}$"),
    db: Session = Depends(get_db),
    _: models.User = Depends(require_auth),
):
    today = date.today()
    if month:
        try:
            parsed = datetime.strptime(month, "%Y-%m")
        except ValueError as exc:
            raise HTTPException(status_code=422, detail="Invalid month. Use the YYYY-MM format.") from exc
        year, mon = parsed.year, parsed.month
    else:
        year, mon = today.year, today.month
    if (year, mon) > (today.year, today.month):
        raise HTTPException(status_code=422, detail="Future months can't be summarised yet.")

    start, end = month_bounds(year, mon)
    is_current = (year, mon) == (today.year, today.month)
    effective_end = today if is_current else end
    settings = get_or_create_settings(db)

    rows = (
        db.query(models.Expense)
        .filter(models.Expense.date >= start, models.Expense.date <= effective_end)
        .all()
    )
    total = sum(row.amount for row in rows)

    grouped: dict[str, float] = {}
    for row in rows:
        grouped[row.category] = grouped.get(row.category, 0.0) + row.amount
    breakdown = dict(sorted(grouped.items(), key=lambda item: item[1], reverse=True))
    highest = None
    if breakdown:
        name, amount = next(iter(breakdown.items()))
        highest = {
            "name": name,
            "amount": round(amount, 2),
            "percentage": round(amount / total * 100, 1) if total else 0.0,
        }

    prev_year, prev_mon = (year - 1, 12) if mon == 1 else (year, mon - 1)
    prev_start, prev_end = month_bounds(prev_year, prev_mon)
    prev_total = (
        db.query(func.coalesce(func.sum(models.Expense.amount), 0.0))
        .filter(models.Expense.date >= prev_start, models.Expense.date <= prev_end)
        .scalar()
    )
    change_pct = round((total - prev_total) / prev_total * 100, 1) if prev_total else None

    daily: dict[date, float] = {}
    day = start
    while day <= effective_end:
        daily[day] = 0.0
        day += timedelta(days=1)
    for row in rows:
        daily[row.date] = daily.get(row.date, 0.0) + row.amount

    days_elapsed = today.day if is_current else end.day
    return {
        "month": f"{year:04d}-{mon:02d}",
        "total_spent": round(total, 2),
        "monthly_budget": settings.monthly_budget,
        "remaining_budget": round(settings.monthly_budget - total, 2),
        "daily_average": round(total / days_elapsed, 2),
        "prev_month_total": round(prev_total, 2),
        "month_change_pct": change_pct,
        "highest_category": highest,
        "category_breakdown": {key: round(value, 2) for key, value in breakdown.items()},
        "daily_totals": [
            {"date": day_key.isoformat(), "amount": round(amount, 2)}
            for day_key, amount in daily.items()
        ],
    }


@app.put("/settings/budget", response_model=BudgetRead)
def update_budget(
    payload: BudgetUpdate,
    db: Session = Depends(get_db),
    _: models.User = Depends(require_auth),
):
    settings = get_or_create_settings(db)
    settings.monthly_budget = payload.monthly_budget
    db.commit()
    db.refresh(settings)
    return settings


# --- Static frontend (served by the API so one service handles everything) ---

frontend_dir = Path(os.getenv("FRONTEND_DIR") or (Path(__file__).resolve().parent.parent / "frontend"))
if frontend_dir.is_dir():
    app.mount("/", StaticFiles(directory=str(frontend_dir), html=True), name="frontend")
