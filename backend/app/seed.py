"""Fills the database with a demo business so the app can be tried right away.

Run:  python -m app.seed          (Docker: docker compose exec backend python -m app.seed)
Running it again does nothing if the demo manager already exists.
"""
from datetime import date, time, timedelta

from sqlalchemy import select

from .database import Base, SessionLocal, engine
from .models import Availability, Business, ChatMessage, Role, Shift, User
from .security import hash_password

MANAGER = {"name": "Eya Ibdelli", "email": "eya@shiftsync.tn", "password": "ShiftSync2027"}
EMPLOYEE_PASSWORD = "Team2027"

# name, email, max hours/week, {weekday: (start, end)}
EMPLOYEES = [
    ("Sara Ben Ali", "sara@shiftsync.tn", 30, {d: ("07:00", "15:00") for d in range(0, 6)}),
    ("Omar Trabelsi", "omar@shiftsync.tn", 40, {d: ("12:00", "22:00") for d in range(0, 7)}),
    ("Lina Haddad", "lina@shiftsync.tn", 24, {d: ("07:00", "22:00") for d in (0, 2, 4, 5)}),
    ("Youssef Mansour", "youssef@shiftsync.tn", 35, {d: ("07:00", "22:00") for d in (1, 3, 5, 6)}),
    ("Ines Gharbi", "ines@shiftsync.tn", 20, {d: ("14:00", "22:00") for d in (0, 1, 2, 3, 4)}),
]

SHIFTS = [  # title, start, end, staff needed
    ("Morning", "08:00", "14:00", 2),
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
            business_id=business.id,
            name=MANAGER["name"],
            email=MANAGER["email"],
            password_hash=hash_password(MANAGER["password"]),
            role=Role.manager,
        )
        db.add(manager)

        employee_hash = hash_password(EMPLOYEE_PASSWORD)
        staff = []
        for name, email, hours, windows in EMPLOYEES:
            user = User(
                business_id=business.id,
                name=name,
                email=email,
                password_hash=employee_hash,
                role=Role.employee,
                max_hours_per_week=hours,
            )
            user.availability = [
                Availability(weekday=d, start_time=t(s), end_time=t(e)) for d, (s, e) in windows.items()
            ]
            db.add(user)
            staff.append(user)

        # Shifts for this week and next week, left unassigned so the auto-scheduler can be tried.
        monday = date.today() - timedelta(days=date.today().weekday())
        for offset in range(14):
            day = monday + timedelta(days=offset)
            for title, start, end, needed in SHIFTS:
                db.add(Shift(business_id=business.id, title=title, date=day,
                             start_time=t(start), end_time=t(end), required_staff=needed))

        db.flush()
        db.add_all([
            ChatMessage(business_id=business.id, user_id=manager.id,
                        content="Welcome to ShiftSync, team! The schedule for this week is coming soon."),
            ChatMessage(business_id=business.id, user_id=staff[0].id,
                        content="Thanks Eya! I added my availability."),
        ])
        db.commit()

    print("Demo business created: Café Jasmin")
    print(f"  Manager : {MANAGER['email']} / {MANAGER['password']}")
    for _, email, _, _ in EMPLOYEES:
        print(f"  Employee: {email} / {EMPLOYEE_PASSWORD}")


if __name__ == "__main__":
    main()
