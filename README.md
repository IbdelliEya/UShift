# ShiftSync

**Smart shift scheduling for small businesses.** Managers plan the week in one click, employees share when they can work, everyone clocks in from the browser and the team stays in touch through a live chat.

![Weekly schedule](docs/screenshots/schedule.png)

## Features

| | |
|---|---|
| **Accounts & roles** | A manager creates the business and adds employees. Managers and employees see different screens and have different permissions. |
| **Automatic scheduling** | Builds the weekly schedule with Google OR-Tools (CP-SAT). It respects each person's availability and weekly hour limit, never double-books anyone, and spreads hours fairly. The manager reviews the proposal before saving it. |
| **Availability** | Employees add the time windows they can work for each weekday. |
| **Time clock** | Clock in and out in one click. Managers see who is working and the hours done this week. |
| **Live team chat** | Real-time messages over WebSockets, separated per business. |

![Auto-schedule proposal](docs/screenshots/auto-schedule.png)

## Tech stack

- **Backend:** Python 3.12, FastAPI, SQLAlchemy 2, PostgreSQL, OR-Tools, JWT authentication
- **Frontend:** React 19, TypeScript, Vite
- **Infrastructure:** Docker, Docker Compose, nginx, Render

```
frontend (React)  ──HTTP / WebSocket──▶  backend (FastAPI)  ──▶  PostgreSQL
                                              │
                                              └── OR-Tools scheduler
```

## Security

- Passwords hashed with **bcrypt**; minimum 8 characters with letters and numbers.
- Short-lived **JWT** access tokens, kept in `sessionStorage` (cleared when the tab closes).
- **Rate limiting** on login and registration, and on chat messages.
- Login gives the same answer and takes the same time whether the email exists or not, so accounts cannot be discovered.
- **Data isolation:** every query is scoped to the user's business; one business can never read another's data.
- Role checks on every manager action (server-side, not only in the UI).
- WebSocket: token sent in the first message (never in the URL) and the `Origin` header is checked.
- Security headers (HSTS, `X-Frame-Options`, `nosniff`, `Referrer-Policy`), strict CORS, API docs disabled in production.
- The API refuses to start in production without a strong `SECRET_KEY`.
- Containers run as a non-root user.

## Run it locally

### With Docker (easiest)

```bash
docker compose up --build
```

Open <http://localhost:8080> and create your business, or load the demo team:

```bash
docker compose exec backend python -m app.seed
```

Demo logins: manager `eya@shiftsync.tn` / `ShiftSync2027`, employees `sara@`, `omar@`, `lina@`, `youssef@`, `ines@shiftsync.tn` / `Team2027`.

### Without Docker

Requirements: Python 3.12+, Node 20+, PostgreSQL.

```bash
# Backend
cd backend
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp ../.env.example .env          # then edit DATABASE_URL and SECRET_KEY
uvicorn app.main:app --reload    # http://localhost:8000

# Frontend (in a second terminal)
cd frontend
npm install --legacy-peer-deps
npm run dev                      # http://localhost:5173
```

### Tests

```bash
cd backend
pytest
```

The tests cover authentication, rate limiting, roles, data isolation between businesses, the scheduler rules, the time clock and the chat.

## Deploy on Render

1. Fork or clone this repository to your GitHub account.
2. In Render, choose **New → Blueprint** and select the repository. `render.yaml` creates the database, the API and the web app.
3. When asked for the values:
   - `CORS_ORIGINS` → the web app address, e.g. `https://shiftsync-web.onrender.com`
   - `VITE_API_URL` → the API address, e.g. `https://shiftsync-api.onrender.com`
4. Deploy. `SECRET_KEY` is generated automatically.

> On the free plan the API sleeps after 15 minutes without traffic, so the first request can take about a minute.

## Screenshots

| Time clock | Team chat |
|---|---|
| ![Time clock](docs/screenshots/time-clock.png) | ![Team chat](docs/screenshots/chat.png) |

## Roadmap

- HR assistant that answers questions about company policies
- Upload of sick notes with automatic text extraction
- Shift swap requests between employees
- Email notifications when the schedule is published

## Author

**Eya Ibdelli** — Computer Science student at ISAMM, Tunisia
[GitHub](https://github.com/IbdelliEya)
