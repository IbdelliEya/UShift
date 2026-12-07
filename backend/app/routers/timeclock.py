from datetime import date, datetime, time, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from ..database import get_db
from ..deps import get_current_user, require_manager
from ..models import BreakEntry, TimeEntry, User
from ..scheduler import week_bounds
from ..schemas import MyTimeOut, TeamHoursRow, TimeEntryOut

router = APIRouter(prefix="/api/timeclock", tags=["time clock"])


def _now() -> datetime:
    return datetime.now(timezone.utc)


def open_entry(db: Session, user_id: int) -> TimeEntry | None:
    return db.scalar(
        select(TimeEntry)
        .where(TimeEntry.user_id == user_id, TimeEntry.clock_out.is_(None))
        .options(selectinload(TimeEntry.breaks))
    )


def open_break(entry: TimeEntry | None) -> BreakEntry | None:
    if entry is None:
        return None
    return next((b for b in entry.breaks if b.end is None), None)


def _week_range(day: date) -> tuple[datetime, datetime]:
    monday, _ = week_bounds(day)
    start = datetime.combine(monday, time.min, tzinfo=timezone.utc)
    return start, start + timedelta(days=7)


def _hours(entries: list[TimeEntry], start: datetime, end: datetime) -> float:
    """Worked hours inside [start, end), breaks not counted."""
    total = timedelta()
    now = _now()
    for e in entries:
        clock_in = max(e.clock_in, start)
        clock_out = min(e.clock_out or now, end)
        if clock_out > clock_in:
            total += clock_out - clock_in - e.break_time(min(now, clock_out))
    return round(max(total, timedelta()).total_seconds() / 3600, 2)


def _entries_in(db: Session, user_ids: list[int], start: datetime, end: datetime) -> list[TimeEntry]:
    return list(
        db.scalars(
            select(TimeEntry)
            .where(
                TimeEntry.user_id.in_(user_ids),
                TimeEntry.clock_in < end,
                (TimeEntry.clock_out.is_(None)) | (TimeEntry.clock_out > start),
            )
            .options(selectinload(TimeEntry.breaks))
            .order_by(TimeEntry.clock_in.desc())
        ).all()
    )


@router.post("/clock-in", response_model=TimeEntryOut, status_code=status.HTTP_201_CREATED)
def clock_in(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if open_entry(db, user.id):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "You are already clocked in")
    entry = TimeEntry(user_id=user.id, clock_in=_now())
    db.add(entry)
    db.commit()
    return entry


@router.post("/break-start", response_model=TimeEntryOut)
def break_start(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    entry = open_entry(db, user.id)
    if entry is None:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Clock in before taking a break")
    if open_break(entry):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "You are already on a break")
    entry.breaks.append(BreakEntry(start=_now()))
    db.commit()
    return entry


@router.post("/break-end", response_model=TimeEntryOut)
def break_end(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    entry = open_entry(db, user.id)
    current = open_break(entry)
    if current is None:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "You are not on a break")
    current.end = _now()
    db.commit()
    return entry


@router.post("/clock-out", response_model=TimeEntryOut)
def clock_out(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    entry = open_entry(db, user.id)
    if entry is None:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "You are not clocked in")
    now = _now()
    current = open_break(entry)
    if current:
        current.end = now
    entry.clock_out = now
    db.commit()
    return entry


@router.get("/me", response_model=MyTimeOut)
def my_time(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    start, end = _week_range(_now().date())
    entries = _entries_in(db, [user.id], start, end)
    entry = open_entry(db, user.id)
    current = open_break(entry)
    return MyTimeOut(
        open_entry=entry,
        on_break_since=current.start if current else None,
        entries=entries[:50],
        hours_this_week=_hours(entries, start, end),
    )


@router.get("/team", response_model=list[TeamHoursRow])
def team_hours(
    week: date | None = Query(default=None),
    manager: User = Depends(require_manager),
    db: Session = Depends(get_db),
):
    start, end = _week_range(week or _now().date())
    team = db.scalars(select(User).where(User.business_id == manager.business_id).order_by(User.name)).all()
    entries = _entries_in(db, [u.id for u in team], start, end)
    rows = []
    for member in team:
        mine = [e for e in entries if e.user_id == member.id]
        current = open_entry(db, member.id)
        rows.append(
            TeamHoursRow(
                user_id=member.id,
                name=member.name,
                hours=_hours(mine, start, end),
                clocked_in=current is not None,
                on_break=open_break(current) is not None,
            )
        )
    return rows
