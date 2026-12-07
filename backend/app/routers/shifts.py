from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from ..breaks import replan_day
from ..database import get_db
from ..deps import get_current_user, require_manager
from ..models import Role, Shift, ShiftAssignment, ShiftBreak, User
from ..scheduler import shift_minutes, week_bounds
from ..schemas import AssignedUser, AssignIn, BreakMove, BreakOut, Candidate, ShiftIn, ShiftOut

router = APIRouter(prefix="/api/shifts", tags=["shifts"])
breaks_router = APIRouter(prefix="/api/breaks", tags=["breaks"])

LOAD = selectinload(Shift.assignments).options(
    selectinload(ShiftAssignment.user), selectinload(ShiftAssignment.breaks)
)


def to_out(shift: Shift) -> ShiftOut:
    return ShiftOut(
        id=shift.id,
        title=shift.title,
        date=shift.date,
        start_time=shift.start_time,
        end_time=shift.end_time,
        required_staff=shift.required_staff,
        assigned=[
            AssignedUser(
                id=a.user.id,
                name=a.user.name,
                breaks=[BreakOut.model_validate(b) for b in a.breaks],
            )
            for a in sorted(shift.assignments, key=lambda a: a.user.name)
        ],
    )


def _get_shift(db: Session, business_id: int, shift_id: int) -> Shift:
    shift = db.scalar(
        select(Shift).where(Shift.id == shift_id, Shift.business_id == business_id).options(LOAD)
    )
    if shift is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Shift not found")
    return shift


def _reload(db: Session, business_id: int, shift_id: int) -> ShiftOut:
    db.expire_all()
    return to_out(_get_shift(db, business_id, shift_id))


@router.get("", response_model=list[ShiftOut])
def week_shifts(
    week: date = Query(..., description="Any day in the week"),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    monday, sunday = week_bounds(week)
    shifts = db.scalars(
        select(Shift)
        .where(Shift.business_id == user.business_id, Shift.date >= monday, Shift.date <= sunday)
        .options(LOAD)
        .order_by(Shift.date, Shift.start_time)
    ).all()
    if user.role == Role.employee:
        shifts = [s for s in shifts if any(a.user_id == user.id for a in s.assignments)]
    return [to_out(s) for s in shifts]


@router.post("", response_model=ShiftOut, status_code=status.HTTP_201_CREATED)
def create_shift(data: ShiftIn, manager: User = Depends(require_manager), db: Session = Depends(get_db)):
    shift = Shift(business_id=manager.business_id, **data.model_dump())
    db.add(shift)
    db.commit()
    return _reload(db, manager.business_id, shift.id)


@router.put("/{shift_id}", response_model=ShiftOut)
def update_shift(shift_id: int, data: ShiftIn, manager: User = Depends(require_manager), db: Session = Depends(get_db)):
    shift = _get_shift(db, manager.business_id, shift_id)
    old_day = shift.date
    for key, value in data.model_dump().items():
        setattr(shift, key, value)
    db.flush()
    replan_day(db, manager.business_id, old_day)
    if shift.date != old_day:
        replan_day(db, manager.business_id, shift.date)
    db.commit()
    return _reload(db, manager.business_id, shift_id)


@router.delete("/{shift_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_shift(shift_id: int, manager: User = Depends(require_manager), db: Session = Depends(get_db)):
    shift = _get_shift(db, manager.business_id, shift_id)
    day = shift.date
    db.delete(shift)
    db.flush()
    replan_day(db, manager.business_id, day)
    db.commit()


@router.put("/{shift_id}/assign", response_model=ShiftOut)
def assign_staff(
    shift_id: int, data: AssignIn, manager: User = Depends(require_manager), db: Session = Depends(get_db)
):
    """Sets who works a shift (replaces the current list) and re-plans that day's breaks."""
    shift = _get_shift(db, manager.business_id, shift_id)
    user_ids = list(dict.fromkeys(data.user_ids))
    if len(user_ids) > shift.required_staff:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "More people than this shift needs")
    if user_ids:
        valid = set(
            db.scalars(
                select(User.id).where(User.id.in_(user_ids), User.business_id == manager.business_id)
            ).all()
        )
        if valid != set(user_ids):
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "Unknown employee")
    shift.assignments.clear()
    db.flush()
    for uid in user_ids:
        shift.assignments.append(ShiftAssignment(user_id=uid))
    db.flush()
    replan_day(db, manager.business_id, shift.date)
    db.commit()
    return _reload(db, manager.business_id, shift_id)


@router.get("/{shift_id}/candidates", response_model=list[Candidate])
def cover_candidates(shift_id: int, manager: User = Depends(require_manager), db: Session = Depends(get_db)):
    """Who could take this shift, best options first, with the reason when someone can't."""
    shift = _get_shift(db, manager.business_id, shift_id)
    monday, sunday = week_bounds(shift.date)
    week = db.scalars(
        select(Shift)
        .where(Shift.business_id == manager.business_id, Shift.date >= monday, Shift.date <= sunday)
        .options(selectinload(Shift.assignments))
    ).all()
    staff = db.scalars(
        select(User)
        .where(User.business_id == manager.business_id, User.role == Role.employee)
        .options(selectinload(User.availability))
        .order_by(User.name)
    ).all()
    length = shift_minutes(shift.start_time, shift.end_time)
    assigned = {a.user_id for a in shift.assignments}

    result = []
    for person in staff:
        mine = [s for s in week if any(a.user_id == person.id for a in s.assignments)]
        minutes = sum(shift_minutes(s.start_time, s.end_time) for s in mine)
        clash = next(
            (s for s in mine if s.id != shift.id and s.date == shift.date
             and s.start_time < shift.end_time and shift.start_time < s.end_time),
            None,
        )
        available = any(
            w.weekday == shift.date.weekday() and w.start_time <= shift.start_time and shift.end_time <= w.end_time
            for w in person.availability
        )
        if person.id in assigned:
            reason = "Already on this shift"
        elif clash:
            reason = f"Already working {clash.title} {clash.start_time:%H:%M}–{clash.end_time:%H:%M}"
        elif not available:
            reason = "Not available at this time"
        elif minutes + length > person.max_hours_per_week * 60:
            reason = f"Would go over {person.max_hours_per_week} h this week"
        else:
            reason = "Available"
        result.append(Candidate(
            user_id=person.id,
            name=person.name,
            eligible=reason == "Available",
            reason=reason,
            week_hours=round(minutes / 60, 1),
            max_hours=person.max_hours_per_week,
        ))
    # Eligible first (most free hours left first), then the closest options, then the impossible ones.
    order = {"Available": 0, "Would": 1, "Not": 2, "Already working": 3, "Already on": 4}
    rank = lambda c: next(v for k, v in order.items() if c.reason.startswith(k))  # noqa: E731
    result.sort(key=lambda c: (rank(c), c.week_hours - c.max_hours, c.name))
    return result


@breaks_router.patch("/{break_id}", response_model=BreakOut)
def move_break(break_id: int, data: BreakMove, manager: User = Depends(require_manager), db: Session = Depends(get_db)):
    """Moves a break to another time inside the same shift (the length stays the same)."""
    item = db.scalar(
        select(ShiftBreak)
        .join(ShiftAssignment)
        .join(Shift)
        .where(ShiftBreak.id == break_id, Shift.business_id == manager.business_id)
        .options(selectinload(ShiftBreak.assignment).selectinload(ShiftAssignment.shift))
    )
    if item is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Break not found")
    shift = item.assignment.shift
    duration = shift_minutes(item.start_time, item.end_time)
    start = data.start_time.hour * 60 + data.start_time.minute
    end = start + duration
    if start < shift.start_time.hour * 60 + shift.start_time.minute or end > (
        shift.end_time.hour * 60 + shift.end_time.minute
    ):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "The break must stay inside the shift")
    for other in item.assignment.breaks:
        o_start = other.start_time.hour * 60 + other.start_time.minute
        o_end = other.end_time.hour * 60 + other.end_time.minute
        if other.id != item.id and o_start < end and start < o_end:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "It overlaps another break")
    item.start_time = data.start_time.replace(second=0, microsecond=0)
    item.end_time = data.start_time.replace(hour=end // 60, minute=end % 60, second=0, microsecond=0)
    db.commit()
    return item
