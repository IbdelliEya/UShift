from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import delete, select
from sqlalchemy.orm import Session, selectinload

from ..breaks import replan_day
from ..database import get_db
from ..deps import require_manager
from ..models import Role, Shift, ShiftAssignment, User
from ..scheduler import Employee, ShiftSlot, Window, solve, week_bounds
from ..schemas import ProposedAssignment, ScheduleApply, ScheduleProposal, ScheduleRequest

router = APIRouter(prefix="/api/schedule", tags=["scheduling"])


@router.post("/generate", response_model=ScheduleProposal)
def generate(data: ScheduleRequest, manager: User = Depends(require_manager), db: Session = Depends(get_db)):
    """Proposes a schedule for the week. Nothing is saved until /apply is called."""
    monday, sunday = week_bounds(data.week_start)
    shifts = db.scalars(
        select(Shift).where(
            Shift.business_id == manager.business_id, Shift.date >= monday, Shift.date <= sunday
        )
    ).all()
    if not shifts:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Create some shifts for this week first")

    staff = db.scalars(
        select(User)
        .where(User.business_id == manager.business_id, User.role == Role.employee)
        .options(selectinload(User.availability))
    ).all()

    result = solve(
        [ShiftSlot(s.id, s.date, s.start_time, s.end_time, s.required_staff) for s in shifts],
        [
            Employee(
                id=u.id,
                max_minutes=u.max_hours_per_week * 60,
                windows=[Window(a.weekday, a.start_time, a.end_time) for a in u.availability],
            )
            for u in staff
        ],
    )
    return ScheduleProposal(
        week_start=monday,
        status=result.status,
        assignments=[ProposedAssignment(shift_id=s, user_id=u) for s, u in result.assignments],
        unfilled=result.unfilled,
        hours_by_user={uid: round(m / 60, 2) for uid, m in result.minutes_by_user.items()},
    )


@router.post("/apply", status_code=status.HTTP_204_NO_CONTENT)
def apply(data: ScheduleApply, manager: User = Depends(require_manager), db: Session = Depends(get_db)):
    """Saves a schedule: replaces all assignments for that week's shifts."""
    monday, sunday = week_bounds(data.week_start)
    week_shift_ids = set(
        db.scalars(
            select(Shift.id).where(
                Shift.business_id == manager.business_id, Shift.date >= monday, Shift.date <= sunday
            )
        ).all()
    )
    staff_ids = set(db.scalars(select(User.id).where(User.business_id == manager.business_id)).all())

    pairs = {(a.shift_id, a.user_id) for a in data.assignments}
    for shift_id, user_id in pairs:
        if shift_id not in week_shift_ids or user_id not in staff_ids:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "Assignment outside your business or week")

    if week_shift_ids:
        db.execute(delete(ShiftAssignment).where(ShiftAssignment.shift_id.in_(week_shift_ids)))
    db.add_all(ShiftAssignment(shift_id=s, user_id=u) for s, u in pairs)
    db.flush()
    for offset in range(7):
        replan_day(db, manager.business_id, monday + timedelta(days=offset))
    db.commit()
