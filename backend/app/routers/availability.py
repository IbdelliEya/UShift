from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import get_current_user, require_manager
from ..models import Availability, User
from ..schemas import AvailabilityIn, AvailabilityOut

router = APIRouter(prefix="/api/availability", tags=["availability"])

MAX_WINDOWS = 30


@router.get("/me", response_model=list[AvailabilityOut])
def my_availability(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return db.scalars(
        select(Availability).where(Availability.user_id == user.id).order_by(Availability.weekday, Availability.start_time)
    ).all()


@router.post("/me", response_model=AvailabilityOut, status_code=status.HTTP_201_CREATED)
def add_availability(data: AvailabilityIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    count = len(db.scalars(select(Availability.id).where(Availability.user_id == user.id)).all())
    if count >= MAX_WINDOWS:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Too many availability windows")
    window = Availability(user_id=user.id, **data.model_dump())
    db.add(window)
    db.commit()
    return window


@router.delete("/me/{window_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_availability(window_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    window = db.scalar(select(Availability).where(Availability.id == window_id, Availability.user_id == user.id))
    if window is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Availability not found")
    db.delete(window)
    db.commit()


@router.get("/team", response_model=list[AvailabilityOut])
def team_availability(manager: User = Depends(require_manager), db: Session = Depends(get_db)):
    return db.scalars(
        select(Availability)
        .join(User, User.id == Availability.user_id)
        .where(User.business_id == manager.business_id)
        .order_by(Availability.user_id, Availability.weekday, Availability.start_time)
    ).all()
