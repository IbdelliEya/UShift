"""The live board: who should be working today and what they are doing right now."""

from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from ..config import get_settings
from ..database import get_db
from ..deps import get_current_user
from ..models import Role, Shift, ShiftAssignment, TimeEntry, User
from ..schemas import ActiveShift, BreakOut, TodayOut, TodayRow
from .timeclock import open_break

router = APIRouter(prefix="/api/today", tags=["today"])

GRACE = timedelta(minutes=5)  # how late someone can be before they show as "late"


def local_now() -> datetime:
    return datetime.now(ZoneInfo(get_settings().timezone))


def _status(now: datetime, day: date, start: time, end: time, entries: list[TimeEntry]) -> str:
    tz = now.tzinfo
    shift_start = datetime.combine(day, start, tzinfo=tz)
    shift_end = datetime.combine(day, end, tzinfo=tz)
    current = next((e for e in entries if e.clock_out is None), None)
    if current:
        return "on_break" if open_break(current) else "working"
    # clocked in for this shift at some point (from an hour before it starts)?
    came = any(e.clock_in >= shift_start - timedelta(hours=1) and e.clock_in < shift_end for e in entries)
    if came:
        return "done"
    if now < shift_start:
        return "upcoming"
    if now >= shift_end:
        return "missed"
    return "due" if now < shift_start + GRACE else "late"


@router.get("", response_model=TodayOut)
def today(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    now = local_now()
    day = now.date()

    shifts = db.scalars(
        select(Shift)
        .where(Shift.business_id == user.business_id, Shift.date == day)
        .options(
            selectinload(Shift.assignments).options(
                selectinload(ShiftAssignment.user), selectinload(ShiftAssignment.breaks)
            )
        )
        .order_by(Shift.start_time)
    ).all()

    people_ids = {a.user_id for s in shifts for a in s.assignments}
    if user.role == Role.manager:
        team_ids = set(db.scalars(select(User.id).where(User.business_id == user.business_id)).all())
    else:
        team_ids = {user.id}

    day_start = datetime.combine(day, time.min, tzinfo=now.tzinfo).astimezone(timezone.utc)
    entries = db.scalars(
        select(TimeEntry)
        .where(
            TimeEntry.user_id.in_(team_ids),
            (TimeEntry.clock_out.is_(None)) | (TimeEntry.clock_in >= day_start),
        )
        .options(selectinload(TimeEntry.breaks))
    ).all()
    by_user: dict[int, list[TimeEntry]] = {}
    for e in entries:
        by_user.setdefault(e.user_id, []).append(e)

    rows: list[TodayRow] = []
    active: list[ActiveShift] = []
    for shift in shifts:
        present = 0
        for a in shift.assignments:
            mine = by_user.get(a.user_id, [])
            state = _status(now, day, shift.start_time, shift.end_time, mine)
            if state == "working":
                present += 1
            if a.user_id not in team_ids:
                continue
            current = next((e for e in mine if e.clock_out is None), None)
            current_break = open_break(current)
            rows.append(TodayRow(
                user_id=a.user_id,
                name=a.user.name,
                shift_id=shift.id,
                shift_title=shift.title,
                start_time=shift.start_time,
                end_time=shift.end_time,
                breaks=[BreakOut.model_validate(b) for b in a.breaks],
                status=state,
                clocked_in_at=current.clock_in if current else None,
                on_break_since=current_break.start if current_break else None,
            ))
        if shift.start_time <= now.time() < shift.end_time:
            active.append(ActiveShift(
                shift_id=shift.id, title=shift.title, start_time=shift.start_time,
                end_time=shift.end_time, required=shift.required_staff, present=present,
            ))

    # People clocked in without a shift today.
    if user.role == Role.manager:
        names = dict(db.execute(select(User.id, User.name).where(User.id.in_(team_ids))).all())
        for uid, mine in by_user.items():
            current = next((e for e in mine if e.clock_out is None), None)
            if current and uid not in people_ids:
                current_break = open_break(current)
                rows.append(TodayRow(
                    user_id=uid, name=names.get(uid, "?"), shift_id=None, shift_title=None,
                    start_time=None, end_time=None,
                    status="on_break" if current_break else "unscheduled",
                    clocked_in_at=current.clock_in,
                    on_break_since=current_break.start if current_break else None,
                ))

    return TodayOut(date=day, now=now.time().replace(second=0, microsecond=0), rows=rows, active_shifts=active)
