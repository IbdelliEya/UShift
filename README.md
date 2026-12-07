# ShiftSync

**A simple workforce management platform for small teams** (cafés, shops, call centers). Plan the week in one click, give everyone fair breaks and lunches automatically, see who is working right now, and find cover in seconds when a spot is empty.

![Live board](docs/screenshots/today.png)

## ✨ Highlights: the smart engine

| | |
|---|---|
| 🧠 **AI-powered scheduling** | The week is built by a **constraint-optimization engine** (Google OR-Tools CP-SAT), the same family of AI techniques used for airline crews and hospital rosters. It weighs every possible assignment against hard rules (availability, weekly hour limits, no double-booking) and goals (fill every spot, spread hours fairly) and finds the best plan in under a second. |
| ☕ **Intelligent break planning** | Breaks and lunches are placed automatically from each shift's length and **staggered across the team**, so the floor is never left empty and nobody gets two breaks back to back. |
| 🎯 **Explainable cover recommendations** | When a spot is open, ShiftSync ranks who should take it and explains every "no" in plain words, so the manager decides in seconds and trusts the result. |
| 🚨 **Live anomaly alerts** | The Today board watches the time clock against the plan and flags late arrivals, breaks running long and understaffed shifts as they happen. |

## Features

### For managers
| | |
|---|---|
| **Live board (Today)** | Who is working, on break, late or missing right now, on a timeline with every break and lunch. Shows how many people are on the floor per shift and lists what needs attention (late arrivals, breaks running long, understaffed shifts). Refreshes on its own. |
| **Schedule by person** | The whole team on one screen: each person's shifts per day, their hours against their weekly limit, and a row of open spots. A "by day" view is also available. |
| **Auto-schedule** | Google OR-Tools (CP-SAT) fills the week while respecting availability, weekly hour limits and no double-booking, and spreads hours fairly. Preview first, then save. |
| **Breaks and lunches** | Planned automatically from the shift length (4 h+: one 15-min break; 6 h+: two breaks and a lunch; 8 h+: one-hour lunch) and **staggered** so the floor is never left empty. Managers can move any break. |
| **Find cover** | Click an open spot to see who can take it, best option first, with a clear reason for everyone else ("Not available at this time", "Would go over 32 h this week", "Already working Evening"). Assign in one click, or as an exception. |
| **Team and hours** | Add employees with a weekly hour limit, see their availability and the hours worked this week. |

### For employees
| | |
|---|---|
| **My day** | Clock in, start and end breaks, clock out. See today's shift with breaks and a countdown to the next one. |
| **My week** | Upcoming shifts with break and lunch times. |
| **Availability** | Choose the times you can work each weekday. |
| **Team chat** | Real-time messages with the team. |

![Schedule by person](docs/screenshots/schedule.png)

### Accessible by design
- Light, dark or automatic theme, three text sizes and a high-contrast mode (saved per browser).
- Full keyboard use: skip link, visible focus, dialogs that keep focus and close with Escape, ← / → to change week.
- Screen-reader friendly: real headings and landmarks, labelled controls, timeline bars described in words, live announcements for chat and confirmations.
- Respects "reduce motion", and works on phones with a bottom navigation bar.

| Find cover | Employee view | Dark mode | Phone |
|---|---|---|---|
| ![Find cover](docs/screenshots/find-cover.png) | ![Employee](docs/screenshots/employee-today.png) | ![Dark mode](docs/screenshots/dark-mode.png) | ![Mobile](docs/screenshots/mobile.png) |

## Tech stack

- **Backend:** Python 3.12, FastAPI, SQLAlchemy 2, PostgreSQL, OR-Tools, JWT authentication
- **Frontend:** React 19, TypeScript, Vite (no UI library, hand-written CSS)
- **Infrastructure:** Docker, Docker Compose, nginx, Render

```
frontend (React)  ──HTTP / WebSocket──▶  backend (FastAPI)  ──▶  PostgreSQL
                                              ├── OR-Tools scheduler
                                              └── break planner
```

## Security

- Passwords hashed with **bcrypt**; minimum 8 characters with letters and numbers.
- Short-lived **JWT** access tokens, kept in `sessionStorage` (cleared when the tab closes).
- **Rate limiting** on login and registration, and on chat messages.
- Login gives the same answer and takes the same time whether the email exists or not.
- **Data isolation:** every query is scoped to the user's business. Employees only see their own shifts and their own time-clock data.
- Role checks on every manager action, on the server.
- WebSocket: token sent in the first message (never in the URL) and the `Origin` header is checked.
- Security headers (HSTS, CSP in the Docker setup, `X-Frame-Options`, `nosniff`, `Referrer-Policy`), strict CORS, API docs disabled in production.
- The API refuses to start in production without a strong `SECRET_KEY`. Containers run as a non-root user.

## Run it locally

### With Docker (easiest)

```bash
docker compose up --build
docker compose exec backend python -m app.seed     # optional demo team
```

Open <http://localhost:8080>.

Demo logins: manager `eya@shiftsync.tn` / `ShiftSync2027`; employees `sara@`, `omar@`, `lina@`, `youssef@`, `ines@`, `amine@shiftsync.tn` / `Team2027`.
This week is already scheduled (with breaks); next week is empty so you can try **Auto-schedule**. If a shift is running when you load the demo, people are already clocked in.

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

20 tests: authentication, rate limiting, roles, data isolation, scheduler rules, break planning and staggering, cover suggestions, the time clock with breaks, the live board and the chat.

## Deploy on Render

1. Push this repository to GitHub.
2. In Render, choose **New → Blueprint** and select the repository. `render.yaml` creates the database, the API and the web app.
3. When asked for the values:
   - `CORS_ORIGINS` → the web app address, e.g. `https://shiftsync-web.onrender.com`
   - `VITE_API_URL` → the API address, e.g. `https://shiftsync-api.onrender.com`
4. Deploy. Render creates a random `SECRET_KEY` for you. `TIMEZONE` defaults to `Africa/Tunis`.

> On the free plan the API sleeps after 15 minutes without traffic, so the first request can take about a minute.

## Roadmap

- 🤖 **HR assistant (RAG):** answers questions about company policies from the business's own documents
- 📄 **Smart sick notes (OCR):** reads uploaded medical certificates and pre-fills the absence
- 📈 **Demand forecasting:** suggests how many people each shift needs from past activity
- Leave requests and shift swaps between employees

## Author

**Eya Ibdelli** · Computer Science student at ISAMM, Tunisia · [GitHub](https://github.com/IbdelliEya)
