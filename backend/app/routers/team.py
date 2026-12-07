from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import get_current_user, require_manager
from ..models import Role, User
from ..schemas import EmployeeCreate, EmployeeUpdate, UserOut
from ..security import hash_password

router = APIRouter(prefix="/api/team", tags=["team"])


def _get_member(db: Session, business_id: int, user_id: int) -> User:
    """Loads a user only if they belong to the caller's business."""
    member = db.scalar(select(User).where(User.id == user_id, User.business_id == business_id))
    if member is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Employee not found")
    return member


@router.get("", response_model=list[UserOut])
def list_team(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return db.scalars(
        select(User).where(User.business_id == user.business_id).order_by(User.role, User.name)
    ).all()


@router.post("", response_model=UserOut, status_code=status.HTTP_201_CREATED)
def add_employee(data: EmployeeCreate, manager: User = Depends(require_manager), db: Session = Depends(get_db)):
    email = data.email.lower()
    if db.scalar(select(User).where(User.email == email)):
        raise HTTPException(status.HTTP_409_CONFLICT, "An account with this email already exists")
    employee = User(
        business_id=manager.business_id,
        name=data.name.strip(),
        email=email,
        password_hash=hash_password(data.password),
        role=Role.employee,
        max_hours_per_week=data.max_hours_per_week,
    )
    db.add(employee)
    db.commit()
    return employee


@router.patch("/{user_id}", response_model=UserOut)
def update_employee(
    user_id: int, data: EmployeeUpdate, manager: User = Depends(require_manager), db: Session = Depends(get_db)
):
    member = _get_member(db, manager.business_id, user_id)
    if data.name is not None:
        member.name = data.name.strip()
    if data.max_hours_per_week is not None:
        member.max_hours_per_week = data.max_hours_per_week
    db.commit()
    return member


@router.delete("/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_employee(user_id: int, manager: User = Depends(require_manager), db: Session = Depends(get_db)):
    member = _get_member(db, manager.business_id, user_id)
    if member.role == Role.manager:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Managers cannot be removed here")
    db.delete(member)
    db.commit()
