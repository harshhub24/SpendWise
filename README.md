# SpendWise

A personal expense tracker built to make everyday spending easier to record, review, and understand. SpendWise combines a responsive dashboard, quick natural-language expense entry, monthly budgeting, charts, and a searchable transaction history.

> **Project status:** The repository contains a working frontend and FastAPI backend. This README documents the implementation currently present in the codebase; it does not imply bank integrations, automatic bank syncing, or AI-powered financial advice.

## Contents

- [Overview](#overview)
- [Features](#features)
- [Screens and analytics](#screens-and-analytics)
- [Technology stack](#technology-stack)
- [Project structure](#project-structure)
- [Architecture](#architecture)
- [Run locally](#run-locally)
- [Configuration](#configuration)
- [Deployment](#deployment)
- [API reference](#api-reference)
- [Data model](#data-model)
- [Security notes](#security-notes)
- [Progressive Web App and offline behaviour](#progressive-web-app-and-offline-behaviour)
- [Troubleshooting](#troubleshooting)
- [Contributing](#contributing)
- [License](#license)

## Overview

SpendWise is designed around a simple workflow:

1. Sign in to your tracker.
2. Add an expense using a short description or the detailed form.
3. Review monthly totals, budget usage, category distribution, and daily spending.
4. Search, filter, edit, delete, or export transactions when needed.

The interface uses Indian Rupees (INR) for currency display and Indian locale formatting for dates and amounts. The backend stores expense dates and amounts and calculates dashboard summaries from the recorded transactions.

## Features

### Expense management

- Add expenses with a title, amount, date, category, payment method, and optional notes.
- Edit existing transactions or delete them after confirmation.
- Record amounts with decimal precision supported by the input schema.
- Browse recent activity from the dashboard.
- Search transaction titles and notes.
- Filter by category, payment method, and date range.

### Quick Add parser

The Quick Add field accepts short descriptions such as:

```text
Chai 20 UPI
Uber 250
Groceries 1450 card
```

The backend parser extracts an amount and uses keyword matching to infer a category and payment method. It is a lightweight rule-based parser, not a generative AI system. If no payment keyword is found, it defaults to UPI; if no category keyword matches, it uses Other.

Supported categories:

- Food
- Travel
- Bills
- Shopping
- Entertainment
- Health
- Other

Supported payment methods:

- UPI
- Cash
- Card
- NetBanking

### Dashboard and budgeting

- Monthly spending total and remaining budget.
- Configurable monthly budget (default: ₹20,000 on first use).
- Budget progress indicator, including warning and over-budget states.
- Average daily spending for the selected month.
- Comparison with the previous month's total, when a previous-month total exists.
- Highest-spending category and category-wise totals.
- Daily spending trend.
- Previous-month navigation; future months cannot be selected.

### Charts and interface

- Category breakdown doughnut chart.
- Daily spending trend chart.
- Light and dark themes, with the selected theme saved in browser storage.
- Responsive desktop and mobile layouts.
- Mobile bottom navigation.
- Toast notifications and confirmation dialogs.

### Account access

- One-time first-run account setup.
- Username and password sign-in.
- Change username and/or password from account settings.
- Logout and session-expiry handling.
- Session tokens with a 30-day expiry.

**Important:** The current backend is designed as a single-owner personal tracker. It creates one account per database and does not associate each expense with a separate user ID. It is not a multi-user SaaS application.

### CSV export

Export the transactions currently loaded in the Transactions view to a CSV file. The export includes:

- Date
- Title
- Amount
- Category
- Payment mode
- Notes

The export follows the active transaction filters because it exports the list currently loaded in the interface.

## Screens and analytics

The application has two main views:

| View | What it provides |
| --- | --- |
| Dashboard | Monthly overview, quick add, budget progress, summary cards, charts, and recent transactions |
| Transactions | Searchable and filterable transaction table, editing/deletion actions, and CSV export |

## Technology stack

| Layer | Technologies |
| --- | --- |
| Frontend | HTML5, CSS3, vanilla JavaScript ES modules |
| Charts | Chart.js |
| Icons | Font Awesome |
| Backend | Python, FastAPI, Uvicorn |
| Validation | Pydantic |
| ORM | SQLAlchemy |
| Database | SQLite by default; PostgreSQL supported through a database URL |
| Configuration | python-dotenv |
| PWA | Web App Manifest and Service Worker |
| Hosting pattern | Static frontend (for example, GitHub Pages) + API backend (for example, Render) |

There is no frontend framework or Node.js build step in the current project. The browser loads the HTML, CSS, and JavaScript files directly.

## Project structure

```text
SpendWise/
├── backend/
│   ├── database.py       # Database URL, SQLAlchemy engine and sessions
│   ├── main.py           # FastAPI app, authentication, expense and summary routes
│   ├── models.py         # SQLAlchemy database models
│   ├── parser.py         # Rule-based Quick Add parser
│   ├── requirements.txt  # Python dependencies
│   ├── schemas.py        # Pydantic request and response schemas
│   └── security.py       # Password hashing and verification
│
└── frontend/
    ├── index.html        # App markup and dialogs
    ├── manifest.json     # PWA manifest
    ├── sw.js             # Static app-shell service worker
    ├── icon.svg
    ├── icon-192.png
    ├── icon-512.png
    ├── icon-maskable-192.png
    ├── icon-maskable-512.png
    ├── apple-touch-icon.png
    ├── css/
    │   ├── auth.css
    │   ├── base.css
    │   ├── components.css
    │   ├── responsive.css
    │   ├── shell.css
    │   └── views.css
    └── js/
        ├── api.js        # HTTP client and session-token handling
        ├── auth.js       # Setup, login and session-expiry UI
        ├── charts.js     # Chart.js visualisations
        ├── config.js     # Backend API base URL
        ├── data.js       # Data loading and rendering
        ├── dialogs.js    # Expense, budget and account dialogs
        ├── main.js       # Application entry point and event wiring
        ├── state.js      # Shared frontend state and constants
        ├── theme.js      # Theme preference
        └── utils.js      # Formatting and UI helpers
```

## Architecture

SpendWise can run in either of these arrangements:

### 1. Split hosting

- The frontend is served as a static site, such as GitHub Pages.
- The FastAPI backend runs separately, such as on Render.
- `frontend/js/config.js` points the browser to the backend URL.
- The frontend sends the login/session token in an `Authorization: Bearer` header.

### 2. Same-origin hosting

- FastAPI serves the frontend directory from the application root when that directory exists.
- Leave `window.SPENDWISE_API_BASE` empty in the frontend configuration.
- The browser and API share an origin, allowing the backend's HttpOnly session cookie to be used.

The frontend communicates with the backend using JSON over HTTP. The backend validates requests with Pydantic, uses SQLAlchemy for persistence, and returns JSON responses.

## Run locally

### Prerequisites

- Python 3.10 or newer is recommended.
- Git.
- A modern browser.

### 1. Clone the repository

```bash
git clone https://github.com/harshhub24/SpendWise.git
cd SpendWise
```

### 2. Create and activate a virtual environment

**Windows (PowerShell):**

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
```

**Windows (Command Prompt):**

```bat
py -m venv .venv
.venv\Scripts\activate.bat
```

**macOS / Linux:**

```bash
python3 -m venv .venv
source .venv/bin/activate
```

### 3. Install backend dependencies

```bash
python -m pip install --upgrade pip
pip install -r backend/requirements.txt
```

### 4. Start the API

```bash
cd backend
uvicorn main:app --reload
```

The API will be available at:

- Application/API: http://127.0.0.1:8000
- Interactive Swagger documentation: http://127.0.0.1:8000/docs
- Health check: http://127.0.0.1:8000/health

Because FastAPI serves the `frontend/` directory when it is present, opening http://127.0.0.1:8000/ loads the application in this setup.

On first launch, create the tracker login using the one-time setup screen. The default SQLite database is created relative to the backend process's working directory (normally `backend/expense_tracker.db` when following the commands above).

### Alternative: run the frontend separately

If you want to serve the frontend with a static development server, configure `frontend/js/config.js` with the API origin first. Then serve the `frontend/` directory using a local static server. For example:

```bash
cd frontend
python -m http.server 5500
```

Open http://127.0.0.1:5500. Ensure the backend is running and the configured API URL points to it.

## Configuration

### Frontend API URL

Edit `frontend/js/config.js`:

```javascript
window.SPENDWISE_API_BASE = "https://your-backend.example.com";
```

Use the backend's public origin, including `https://`, and do not add a trailing slash. For same-origin hosting, use an empty string:

```javascript
window.SPENDWISE_API_BASE = "";
```

The current repository configuration points to a hosted Render backend. Change it when deploying your own instance or running a separate local backend.

### Backend environment variables

The backend reads its own `backend/.env` file using python-dotenv.

| Variable | Purpose | Default |
| --- | --- | --- |
| `DATABASE_URL` | SQLAlchemy database connection URL | `sqlite:///./expense_tracker.db` |
| `FRONTEND_DIR` | Optional path to the static frontend directory | Repository's `frontend/` directory |

Example for local SQLite:

```env
DATABASE_URL=sqlite:///./expense_tracker.db
```

Example PostgreSQL URL:

```env
DATABASE_URL=postgresql+psycopg://USER:PASSWORD@HOST:5432/DATABASE
```

Keep credentials private. Do not commit `.env` files or database passwords to the repository.

## Deployment

A common deployment arrangement is GitHub Pages for the frontend and Render for the backend.

### Backend deployment (Render or another ASGI host)

1. Create a Python web service connected to this repository.
2. Set the service's root directory to `backend` if the platform supports a root directory setting.
3. Install dependencies with:

   ```bash
   pip install -r requirements.txt
   ```

4. Use this start command:

   ```bash
   uvicorn main:app --host 0.0.0.0 --port $PORT
   ```

5. Configure `DATABASE_URL` as a persistent PostgreSQL connection string for a production deployment.
6. If you deploy the frontend separately, set `FRONTEND_DIR` only if you intend the API service to serve a local copy of the frontend.

If the host does not provide a persistent disk, do not rely on the default SQLite file for durable production data. Use a managed persistent database.

### Frontend deployment (GitHub Pages)

1. Open the repository's GitHub Pages settings.
2. Select the branch and folder containing the frontend files (for example, the `main` branch and `/frontend`).
3. Save the Pages configuration and wait for the static site to publish.
4. Confirm that `frontend/js/config.js` contains the correct deployed backend URL.
5. Open the published site and complete the first-run account setup.

The backend currently allows cross-origin requests and the frontend sends a Bearer token for split hosting. Use HTTPS for both services.

## API reference

All expense, summary, and budget endpoints require an authenticated session. Authentication endpoints are public as needed for first-run setup and sign-in.

| Method | Endpoint | Description |
| --- | --- | --- |
| GET | `/health` | Service health check |
| GET | `/auth/status` | Check whether setup is complete and whether the current session is authenticated |
| POST | `/auth/setup` | Create the one-time tracker login |
| POST | `/auth/login` | Sign in and create a session |
| POST | `/auth/logout` | End the current session |
| PUT | `/auth/credentials` | Change username and/or password |
| POST | `/expenses` | Create an expense |
| POST | `/expenses/parse` | Create an expense from Quick Add text |
| GET | `/expenses` | List expenses; supports filters |
| PUT | `/expenses/{expense_id}` | Replace an expense's editable fields |
| DELETE | `/expenses/{expense_id}` | Delete an expense |
| GET | `/summary` | Get dashboard totals for a month |
| PUT | `/settings/budget` | Update the monthly budget |

### Expense list filters

The `GET /expenses` endpoint accepts these optional query parameters:

| Parameter | Meaning |
| --- | --- |
| `category` | Exact category match |
| `payment_mode` | Exact payment method match |
| `search` | Case-insensitive search in title and notes |
| `start_date` | Include expenses on or after this date (`YYYY-MM-DD`) |
| `end_date` | Include expenses on or before this date (`YYYY-MM-DD`) |
| `limit` | Maximum number of results (1–500) |

Example:

```http
GET /expenses?category=Food&start_date=2026-01-01&end_date=2026-01-31
```

### Monthly summary

`GET /summary?month=YYYY-MM` returns:

- Total spending and monthly budget.
- Remaining budget and daily average.
- Previous month's total and percentage change when calculable.
- Highest-spending category.
- Category totals.
- Daily totals for the selected month.

The month parameter is optional and defaults to the current month. Future months are rejected.

### Interactive API docs

When the backend is running, visit http://127.0.0.1:8000/docs to inspect request schemas and try the endpoints.

## Data model

The SQLAlchemy models currently define four tables:

| Table | Purpose |
| --- | --- |
| `expenses` | Expense title, amount, category, payment mode, notes, date, and creation timestamp |
| `settings` | Monthly budget setting |
| `users` | The single tracker username and password hash |
| `auth_sessions` | Hashed session-token identifier, user reference, and expiry |

The default database is SQLite. PostgreSQL can be selected through `DATABASE_URL`; the backend normalizes legacy `postgres://` URLs to `postgresql://`.

## Security notes

The codebase includes several useful security measures:

- Passwords are stored as salted PBKDF2-HMAC-SHA256 hashes, not plaintext.
- Session tokens are generated using a cryptographically secure random generator.
- The database stores a SHA-256 hash of each session token rather than the raw token.
- The same-origin session cookie is HttpOnly and uses SameSite=Lax.
- Sessions expire after 30 days.
- Login attempts are temporarily rate-limited after repeated failures from a client IP.
- Protected expense, summary, and budget routes require authentication.

Security is not a guarantee that a deployment is production-hardened. Before using sensitive financial records, review the hosting provider, HTTPS configuration, database backups and access controls, secret handling, and the risks of storing a Bearer token in browser local storage in split-hosting mode. The current login rate limiter is in-memory and is not a distributed rate limiter. The current application is single-owner, not multi-tenant.

## Progressive Web App and offline behaviour

The frontend includes a Web App Manifest, app icons, and a service worker that caches the static application shell. On supported browsers, users may be able to install SpendWise as an app.

The service worker uses a network-first strategy for page navigations and a cache-first/stale-while-revalidate strategy for same-origin static assets. API calls and third-party CDN requests are not cached by this service worker.

**Offline limitation:** The cached interface may open without a network connection, but expense creation, authentication, dashboard refreshes, and other API-backed operations require the backend to be reachable. This is not a full offline-first data-sync application.

## Troubleshooting

### The frontend says the server is offline

- Check that the backend service is running.
- Open `/health` on the backend URL and confirm it returns an OK status.
- Check `frontend/js/config.js` for the correct API origin.
- Confirm both frontend and backend use HTTPS in a hosted deployment.

### Login or API requests fail after deployment

- Confirm the frontend is calling the intended backend.
- Check the browser developer console and the backend logs.
- Make sure the database is persistent and has not been replaced or reset.
- If the database was reset, the one-time setup flow may be available again.

### Data disappears after a restart

A local SQLite database or a database file on an ephemeral hosting filesystem may not survive service replacement or redeployment. Configure a persistent PostgreSQL database or a persistent disk supported by your host.

### The installed PWA shows an older interface

The service worker caches frontend assets. Its cache version is defined by `CACHE_VERSION` in `frontend/sw.js`. Increment that version when changing cached application files so existing clients can replace the old cache.

## Contributing

Contributions and suggestions are welcome.

1. Fork the repository.
2. Create a focused branch for your change.
3. Keep frontend and backend behaviour consistent.
4. Test the relevant flows locally.
5. Open a pull request describing the change and how it was tested.

For API changes, update the Pydantic schemas and this documentation when endpoint behaviour changes.

## License

No license file is currently present in this repository. Unless a license is added, the code is not explicitly granted an open-source reuse license. Add a `LICENSE` file if you want to specify permissions for using, modifying, and distributing the project.

---

<p align="center">
  Made with care for clearer everyday spending.
</p>
