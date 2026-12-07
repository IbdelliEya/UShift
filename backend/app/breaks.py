"""Break and lunch planning.

Each assigned person gets breaks based on the length of their shift:
  * under 4 h         -> no break
  * 4 h to under 6 h  -> one 15-minute break
  * 6 h to under 8 h  -> 15-minute break, 30-minute lunch, 15-minute break
  * 8 h and more      -> 15-minute break, 60-minute lunch, 15-minute break

Breaks are staggered across the team: each break is placed at the time (in 15-minute
steps, near its ideal moment) where the fewest colleagues are already away, and a shift
that has more than one person is never left empty.
"""

from dataclasses import dataclass
from datetime import date, time

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from .models import BreakKind, Shift, ShiftAssignment, ShiftBreak

STEP = 15            # minutes between candidate start times
FLEX = 45            # how far a break may move from its ideal moment
EDGE = 45            # no break in the first/last 45 minutes of a shift
MIN_GAP = 45         # minutes of work between two breaks of the same person


@dataclass(frozen=True)
class Slot:
    """One person on one shift, in minutes since midnight."""
    assignment_id: int
    shift_id: int
    user_id: int
    start: int
    end: int


@dataclass
class Planned:
    assignment_id: int
    kind: BreakKind
    start: int
    end: int


def to_minutes(value: time) -> int:
    return value.hour * 60 + value.minute


def to_time(minutes: int) -> time:
    return time(minutes // 60, minutes % 60)


def break_rules(length: int) -> list[tuple[BreakKind, int, float]]:
    """(kind, duration in minutes, ideal position as a fraction of the shift)."""
    if length < 4 * 60:
        return []
    if length < 6 * 60:
        return [(BreakKind.short, 15, 0.5)]
    lunch = 30 if length < 8 * 60 else 60
    return [(BreakKind.short, 15, 0.25), (BreakKind.lunch, lunch, 0.5), (BreakKind.short, 15, 0.75)]


def _round(minutes: float) -> int:
    return int(round(minutes / STEP) * STEP)


def plan_breaks(slots: list[Slot]) -> list[Planned]:
    """Plans every break for one day. Pure function, so it is easy to test."""
    requests = []  # (ideal start, user, slot, kind, duration)
    for slot in slots:
        length = slot.end - slot.start
        for kind, duration, position in break_rules(length):
            ideal = _round(slot.start + length * position - duration / 2)
            requests.append((ideal, slot.user_id, slot, kind, duration))
    requests.sort(key=lambda r: (r[0], r[1]))

    staff_per_shift: dict[int, list[Slot]] = {}
    for slot in slots:
        staff_per_shift.setdefault(slot.shift_id, []).append(slot)

    placed: list[tuple[Slot, Planned]] = []
    last_end: dict[int, int] = {}  # assignment -> end of their previous break

    for ideal, _, slot, kind, duration in requests:
        earliest = slot.start + EDGE
        latest = slot.end - EDGE - duration
        if latest < earliest:  # very short shift: allow anywhere inside it
            earliest, latest = slot.start, slot.end - duration
        prev = last_end.get(slot.assignment_id)

        best: tuple[tuple, int] | None = None
        for start in range(max(earliest, ideal - FLEX), min(latest, ideal + FLEX) + 1, STEP):
            end = start + duration
            away = [s for s, p in placed if p.start < end and start < p.end]
            same_shift_away = sum(1 for s in away if s.shift_id == slot.shift_id)
            team_size = len(staff_per_shift[slot.shift_id])
            empties_shift = team_size > 1 and same_shift_away + 1 >= team_size
            too_close = prev is not None and start < prev + MIN_GAP
            overlaps_own = prev is not None and start < prev
            score = (overlaps_own, empties_shift, too_close, same_shift_away, len(away), abs(start - ideal))
            if best is None or score < best[0]:
                best = (score, start)

        if best is None:
            continue
        start = best[1]
        plan = Planned(slot.assignment_id, kind, start, start + duration)
        placed.append((slot, plan))
        last_end[slot.assignment_id] = plan.end

    return [p for _, p in placed]


def replan_day(db: Session, business_id: int, day: date) -> None:
    """Rebuilds the breaks of everyone working on that day (manual edits are replaced)."""
    shifts = db.scalars(
        select(Shift)
        .where(Shift.business_id == business_id, Shift.date == day)
        .options(selectinload(Shift.assignments).selectinload(ShiftAssignment.breaks))
    ).all()
    slots = []
    for shift in shifts:
        for a in shift.assignments:
            a.breaks.clear()
            slots.append(Slot(a.id, shift.id, a.user_id, to_minutes(shift.start_time), to_minutes(shift.end_time)))
    db.flush()
    for plan in plan_breaks(slots):
        db.add(ShiftBreak(
            assignment_id=plan.assignment_id,
            kind=plan.kind,
            start_time=to_time(plan.start),
            end_time=to_time(plan.end),
        ))
