from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from ..database import get_db
from ..deps import get_current_user, require_manager
from ..models import Role, Shift, ShiftAssignment, User
from ..scheduler import week_bounds
from ..schemas import AssignedUser, AssignIn, ShiftIn, ShiftOut

router = APIRouter(prefix="/api/shifts", tags=["shifts"])


def to_out(shift: Shift) -> ShiftOut:
    return ShiftOut(
        id=shift.id,
        title=shift.title,
        date=shift.date,
        start_time=shift.start_time,
        end_time=shift.end_time,
        required_staff=shift.required_staff,
        assigned=[AssignedUser(id=a.user.id, name=a.user.name) for a in shift.assignments],
    )


def _get_shift(db: Session, business_id: int, shift_id: int) -> Shift:
    shift = db.scalar(
        select(Shift)
        .where(Shift.id == shift_id, Shift.business_id == business_id)
        .options(selectinload(Shift.assignments).selectinload(ShiftAssignment.user))
    )
    if shift is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Shift not found")
    return shift


@router.get("", response_model=list[ShiftOut])
def week_shifts(
    week: date = Query(..., description="Any day in the week"),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    monday, sunday = week_bounds(week)
    query = (
        select(Shift)
        .where(Shift.business_id == user.business_id, Shift.date >= monday, Shift.date <= sunday)
        .options(selectinload(Shift.assignments).selectinload(ShiftAssignment.user))
        .order_by(Shift.date, Shift.start_time)
    )
    shifts = db.scalars(query).all()
    if user.role == Role.employee:
        shifts = [s for s in shifts if any(a.user_id == user.id for a in s.assignments)]
    return [to_out(s) for s in shifts]


@router.post("", response_model=ShiftOut, status_code=status.HTTP_201_CREATED)
def create_shift(data: ShiftIn, manager: User = Depends(require_manager), db: Session = Depends(get_db)):
    shift = Shift(business_id=manager.business_id, **data.model_dump())
    db.add(shift)
    db.commit()
    return to_out(_get_shift(db, manager.business_id, shift.id))


@router.put("/{shift_id}", response_model=ShiftOut)
def update_shift(shift_id: int, data: ShiftIn, manager: User = Depends(require_manager), db: Session = Depends(get_db)):
    shift = _get_shift(db, manager.business_id, shift_id)
    for key, value in data.model_dump().items():
        setattr(shift, key, value)
    db.commit()
    return to_out(_get_shift(db, manager.business_id, shift_id))


@router.delete("/{shift_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_shift(shift_id: int, manager: User = Depends(require_manager), db: Session = Depends(get_db)):
    db.delete(_get_shift(db, manager.business_id, shift_id))
    db.commit()


@router.put("/{shift_id}/assign", response_model=ShiftOut)
def assign_staff(
    shift_id: int, data: AssignIn, manager: User = Depends(require_manager), db: Session = Depends(get_db)
):
    """Manually sets who works a shift (replaces the current list)."""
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
    db.commit()
    db.expire_all()
    return to_out(_get_shift(db, manager.business_id, shift_id))
