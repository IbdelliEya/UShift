from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import get_current_user
from ..models import Business, Role, User
from ..rate_limit import auth_limiter, client_ip
from ..schemas import LoginIn, RegisterIn, TokenOut, UserOut
from ..security import create_access_token, hash_password, verify_password_constant_time

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.post("/register", response_model=TokenOut, status_code=status.HTTP_201_CREATED)
def register(data: RegisterIn, request: Request, db: Session = Depends(get_db)):
    """Creates a new business and its first manager account."""
    auth_limiter.check(f"register:{client_ip(request)}")
    email = data.email.lower()
    if db.scalar(select(User).where(User.email == email)):
        raise HTTPException(status.HTTP_409_CONFLICT, "An account with this email already exists")

    business = Business(name=data.business_name.strip())
    db.add(business)
    db.flush()
    user = User(
        business_id=business.id,
        name=data.name.strip(),
        email=email,
        password_hash=hash_password(data.password),
        role=Role.manager,
    )
    db.add(user)
    db.commit()
    return TokenOut(access_token=create_access_token(user.id), user=UserOut.model_validate(user))


@router.post("/login", response_model=TokenOut)
def login(data: LoginIn, request: Request, db: Session = Depends(get_db)):
    auth_limiter.check(f"login:{client_ip(request)}")
    auth_limiter.check(f"login-email:{data.email.lower()}")
    user = db.scalar(select(User).where(User.email == data.email.lower()))
    if not verify_password_constant_time(data.password, user.password_hash if user else None):
        # Same message whether the email exists or not.
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Wrong email or password")
    return TokenOut(access_token=create_access_token(user.id), user=UserOut.model_validate(user))


@router.get("/me", response_model=UserOut)
def me(user: User = Depends(get_current_user)):
    return user
