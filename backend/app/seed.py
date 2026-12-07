"""Fills the database with a demo business so the app can be tried right away.

Run:  python -m app.seed          (Docker: docker compose exec backend python -m app.seed)
Running it again does nothing if the demo manager already exists.

What you get:
  * Café Jasmin, managed by Eya Ibdelli, with 6 employees and their availability;
  * Morning and Evening shifts for this week (already scheduled, with breaks and lunches)
    and for next week (empty, to try the auto-scheduler);
  * if a shift is running right now, people are clocked in: one is on break, one is late.
"""
from datetime import date, datetime, time, timedelta, timezone

from sqlalchemy import select

from .breaks import replan_day
from .database import Base, SessionLocal, engine
from .models import (
    Availability, BreakEntry, Business, ChatMessage, Role, Shift, ShiftAssignment, TimeEntry, User,
)
from .routers.today import local_now
from .scheduler import Employee, ShiftSlot, Window, solve
from .security import hash_password

MANAGER = {"name": "Eya Ibdelli", "email": "eya@ushift.tn", "password": "UShift2027"}
EMPLOYEE_PASSWORD = "Team2027"

# name, email, max hours/week, {weekday: (start, end)}
EMPLOYEES = [
    ("Sara Ben Ali", "sara@ushift.tn", 35, {d: ("07:00", "16:00") for d in range(0, 6)}),
    ("Omar Trabelsi", "omar@ushift.tn", 40, {d: ("12:00", "22:00") for d in range(0, 7)}),
    ("Lina Haddad", "lina@ushift.tn", 32, {d: ("07:00", "22:00") for d in (0, 2, 4, 5, 6)}),
    ("Youssef Mansour", "youssef@ushift.tn", 38, {d: ("07:00", "22:00") for d in (1, 3, 5, 6)}),
    ("Ines Gharbi", "ines@ushift.tn", 24, {d: ("13:00", "22:00") for d in (0, 1, 2, 3, 4)}),
    ("Amine Jaziri", "amine@ushift.tn", 30, {d: ("07:00", "22:00") for d in (0, 1, 2, 3, 6)}),
]

SHIFTS = [  # title, start, end, staff needed
    ("Morning", "08:00", "15:00", 2),
    ("Evening", "14:00", "21:00", 2),
]


def t(value: str) -> time:
    return time.fromisoformat(value)


def main() -> None:
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        if db.scalar(select(User).where(User.email == MANAGER["email"])):
            print("Demo data already exists. Log in with", MANAGER["email"])
            return

        business = Business(name="Café Jasmin")
        db.add(business)
        db.flush()

        manager = User(
            business_id=business.id, name=MANAGER["name"], email=MANAGER["email"],
            password_hash=hash_password(MANAGER["password"]), role=Role.manager,
        )
        db.add(manager)

        employee_hash = hash_password(EMPLOYEE_PASSWORD)
        staff: list[User] = []
        for name, email, hours, windows in EMPLOYEES:
            user = User(
                business_id=business.id, name=name, email=email, password_hash=employee_hash,
                role=Role.employee, max_hours_per_week=hours,
            )
            user.availability = [
                Availability(weekday=d, start_time=t(s), end_time=t(e)) for d, (s, e) in windows.items()
            ]
            db.add(user)
            staff.append(user)

        now = local_now()
        monday = now.date() - timedelta(days=now.weekday())
        this_week: list[Shift] = []
        for offset in range(14):
            day = monday + timedelta(days=offset)
            for title, start, end, needed in SHIFTS:
                shift = Shift(business_id=business.id, title=title, date=day,
                              start_time=t(start), end_time=t(end), required_staff=needed)
                db.add(shift)
                if offset < 7:
                    this_week.append(shift)
        db.flush()

        # Schedule this week with the same solver the app uses, then plan the breaks.
        result = solve(
            [ShiftSlot(s.id, s.date, s.start_time, s.end_time, s.required_staff) for s in this_week],
            [Employee(u.id, u.max_hours_per_week * 60,
                      [Window(a.weekday, a.start_time, a.end_time) for a in u.availability]) for u in staff],
        )
        db.add_all(ShiftAssignment(shift_id=s, user_id=u) for s, u in result.assignments)
        db.flush()
        for offset in range(7):
            replan_day(db, business.id, monday + timedelta(days=offset))
        db.flush()

        _clock_in_current_shift(db, this_week, now)

        db.add_all([
            ChatMessage(business_id=business.id, user_id=manager.id,
                        content="Welcome to UShift, team! This week's schedule is up, with your breaks."),
            ChatMessage(business_id=business.id, user_id=staff[0].id,
                        content="Thanks Eya! Can someone swap Friday morning with me?"),
            ChatMessage(business_id=business.id, user_id=staff[2].id, content="I can take it 🙂"),
        ])
        db.commit()

    print("Demo business created: Café Jasmin")
    print(f"  Manager : {MANAGER['email']} / {MANAGER['password']}")
    for _, email, _, _ in EMPLOYEES:
        print(f"  Employee: {email} / {EMPLOYEE_PASSWORD}")


def _clock_in_current_shift(db, shifts: list[Shift], now: datetime) -> None:
    """Makes the live board interesting: earlier shifts today are worked, whoever works
    right now is clocked in (on break if one is planned now), and the last one is late."""
    tz = now.tzinfo
    # Shifts that already ended today: everyone came and left on time.
    for shift in [s for s in shifts if s.date == now.date() and s.end_time <= now.time()]:
        for i, a in enumerate(shift.assignments):
            start = datetime.combine(shift.date, shift.start_time, tzinfo=tz) + timedelta(minutes=1 + i)
            end = datetime.combine(shift.date, shift.end_time, tzinfo=tz) + timedelta(minutes=2)
            entry = TimeEntry(user_id=a.user_id, clock_in=start.astimezone(timezone.utc),
                              clock_out=end.astimezone(timezone.utc))
            db.add(entry)
            db.flush()
            for b in a.breaks:
                db.add(BreakEntry(
                    time_entry_id=entry.id,
                    start=datetime.combine(shift.date, b.start_time, tzinfo=tz).astimezone(timezone.utc),
                    end=datetime.combine(shift.date, b.end_time, tzinfo=tz).astimezone(timezone.utc),
                ))
    running = [s for s in shifts if s.date == now.date() and s.start_time <= now.time() < s.end_time]
    people = [(s, a) for s in running for a in s.assignments]
    for i, (shift, a) in enumerate(people):
        started = datetime.combine(shift.date, shift.start_time, tzinfo=tz)
        if i == len(people) - 1 and len(people) > 1 and now - started < timedelta(hours=2):
            continue  # late: not clocked in yet
        entry = TimeEntry(user_id=a.user_id, clock_in=(started + timedelta(minutes=2 + i)).astimezone(timezone.utc))
        db.add(entry)
        db.flush()
        for b in a.breaks:
            b_start = datetime.combine(shift.date, b.start_time, tzinfo=tz)
            b_end = datetime.combine(shift.date, b.end_time, tzinfo=tz)
            if b_end <= now:
                db.add(BreakEntry(time_entry_id=entry.id, start=b_start.astimezone(timezone.utc),
                                  end=b_end.astimezone(timezone.utc)))
            elif b_start <= now:
                db.add(BreakEntry(time_entry_id=entry.id, start=b_start.astimezone(timezone.utc)))


if __name__ == "__main__":
    main()
