from datetime import date, datetime, time

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator, model_validator

from .models import Role


def _check_times(start: time, end: time) -> None:
    if end <= start:
        raise ValueError("end_time must be after start_time")


def _check_password(value: str) -> str:
    if not any(c.isdigit() for c in value) or not any(c.isalpha() for c in value):
        raise ValueError("password must contain letters and numbers")
    return value


# ---------- auth ----------
class RegisterIn(BaseModel):
    business_name: str = Field(min_length=2, max_length=120)
    name: str = Field(min_length=2, max_length=120)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)

    @field_validator("password")
    @classmethod
    def strong_password(cls, value: str) -> str:
        return _check_password(value)


class LoginIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    email: EmailStr
    role: Role
    max_hours_per_week: int


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


# ---------- team ----------
class EmployeeCreate(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    max_hours_per_week: int = Field(default=40, ge=1, le=60)

    @field_validator("password")
    @classmethod
    def strong_password(cls, value: str) -> str:
        return _check_password(value)


class EmployeeUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=120)
    max_hours_per_week: int | None = Field(default=None, ge=1, le=60)


# ---------- availability ----------
class AvailabilityIn(BaseModel):
    weekday: int = Field(ge=0, le=6)
    start_time: time
    end_time: time

    @model_validator(mode="after")
    def valid_range(self):
        _check_times(self.start_time, self.end_time)
        return self


class AvailabilityOut(AvailabilityIn):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int


# ---------- shifts ----------
class ShiftIn(BaseModel):
    title: str = Field(min_length=1, max_length=80)
    date: date
    start_time: time
    end_time: time
    required_staff: int = Field(default=1, ge=1, le=20)

    @model_validator(mode="after")
    def valid_range(self):
        _check_times(self.start_time, self.end_time)
        return self


class BreakOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    kind: str
    start_time: time
    end_time: time


class BreakMove(BaseModel):
    start_time: time


class AssignedUser(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    breaks: list[BreakOut] = []


class Candidate(BaseModel):
    user_id: int
    name: str
    eligible: bool
    reason: str
    week_hours: float
    max_hours: int


class ShiftOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    date: date
    start_time: time
    end_time: time
    required_staff: int
    assigned: list[AssignedUser] = []


class AssignIn(BaseModel):
    user_ids: list[int] = Field(max_length=20)


# ---------- scheduling ----------
class ScheduleRequest(BaseModel):
    week_start: date  # any day of the week; the Monday is used


class ProposedAssignment(BaseModel):
    shift_id: int
    user_id: int


class ScheduleProposal(BaseModel):
    week_start: date
    status: str
    assignments: list[ProposedAssignment]
    unfilled: dict[int, int]  # shift_id -> missing staff
    hours_by_user: dict[int, float]


class ScheduleApply(BaseModel):
    week_start: date
    assignments: list[ProposedAssignment] = Field(max_length=2000)


# ---------- time clock ----------
class TimeEntryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    clock_in: datetime
    clock_out: datetime | None
    break_minutes: int = 0


class MyTimeOut(BaseModel):
    open_entry: TimeEntryOut | None
    on_break_since: datetime | None = None
    entries: list[TimeEntryOut]
    hours_this_week: float


# ---------- today board ----------
class TodayRow(BaseModel):
    user_id: int
    name: str
    shift_id: int | None
    shift_title: str | None
    start_time: time | None
    end_time: time | None
    breaks: list[BreakOut] = []
    status: str  # upcoming, due, late, working, on_break, done, missed, unscheduled
    clocked_in_at: datetime | None = None
    on_break_since: datetime | None = None


class ActiveShift(BaseModel):
    shift_id: int
    title: str
    start_time: time
    end_time: time
    required: int
    present: int


class TodayOut(BaseModel):
    date: date
    now: time
    rows: list[TodayRow]
    active_shifts: list[ActiveShift]


class TeamHoursRow(BaseModel):
    user_id: int
    name: str
    hours: float
    clocked_in: bool
    on_break: bool = False


# ---------- chat ----------
class ChatMessageOut(BaseModel):
    id: int
    user_id: int
    user_name: str
    content: str
    created_at: datetime
