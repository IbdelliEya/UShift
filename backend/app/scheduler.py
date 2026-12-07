"""Automatic weekly scheduling with Google OR-Tools (CP-SAT constraint solver).

Rules:
  * an employee can only take a shift that fits inside one of their availability windows;
  * an employee never works two overlapping shifts;
  * an employee never goes over their maximum weekly hours;
  * each shift gets at most its required number of staff.
Goal: fill as many shift slots as possible, then spread the hours as evenly as possible.
"""

from dataclasses import dataclass
from datetime import date, datetime, time

from ortools.sat.python import cp_model


@dataclass(frozen=True)
class ShiftSlot:
    id: int
    date: date
    start: time
    end: time
    required: int


@dataclass(frozen=True)
class Window:
    weekday: int
    start: time
    end: time


@dataclass
class Employee:
    id: int
    max_minutes: int
    windows: list[Window]


@dataclass
class Result:
    status: str
    assignments: list[tuple[int, int]]  # (shift_id, user_id)
    unfilled: dict[int, int]
    minutes_by_user: dict[int, int]


def _minutes(t: time) -> int:
    return t.hour * 60 + t.minute


def _duration(shift: ShiftSlot) -> int:
    return _minutes(shift.end) - _minutes(shift.start)


def _available(employee: Employee, shift: ShiftSlot) -> bool:
    weekday = shift.date.weekday()
    return any(
        w.weekday == weekday and w.start <= shift.start and w.end >= shift.end
        for w in employee.windows
    )


def _overlap(a: ShiftSlot, b: ShiftSlot) -> bool:
    if a.date != b.date:
        return False
    return a.start < b.end and b.start < a.end


def solve(shifts: list[ShiftSlot], employees: list[Employee], time_limit_s: float = 10.0) -> Result:
    model = cp_model.CpModel()
    x: dict[tuple[int, int], cp_model.IntVar] = {}

    for s in shifts:
        for e in employees:
            if _available(e, s):
                x[s.id, e.id] = model.new_bool_var(f"x_{s.id}_{e.id}")

    # Each shift: at most the required number of people.
    for s in shifts:
        candidates = [x[s.id, e.id] for e in employees if (s.id, e.id) in x]
        if candidates:
            model.add(sum(candidates) <= s.required)

    # No overlapping shifts for the same person.
    for i, a in enumerate(shifts):
        for b in shifts[i + 1:]:
            if _overlap(a, b):
                for e in employees:
                    if (a.id, e.id) in x and (b.id, e.id) in x:
                        model.add(x[a.id, e.id] + x[b.id, e.id] <= 1)

    # Weekly hour limit and load tracking for fairness.
    total_minutes = sum(_duration(s) * s.required for s in shifts) or 1
    max_load = model.new_int_var(0, total_minutes, "max_load")
    loads: dict[int, cp_model.LinearExpr] = {}
    for e in employees:
        load = sum(_duration(s) * x[s.id, e.id] for s in shifts if (s.id, e.id) in x)
        loads[e.id] = load
        model.add(load <= e.max_minutes)
        model.add(load <= max_load)

    filled = sum(x.values()) if x else 0
    # Filling a slot always matters more than balancing hours.
    model.maximize(filled * (total_minutes + 1) - max_load)

    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = time_limit_s
    solver.parameters.num_workers = 4
    status = solver.solve(model)

    if status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        return Result("no_solution", [], {s.id: s.required for s in shifts}, {e.id: 0 for e in employees})

    assignments = [(sid, uid) for (sid, uid), var in x.items() if solver.value(var)]
    filled_count: dict[int, int] = {}
    for sid, _ in assignments:
        filled_count[sid] = filled_count.get(sid, 0) + 1
    unfilled = {
        s.id: s.required - filled_count.get(s.id, 0)
        for s in shifts
        if filled_count.get(s.id, 0) < s.required
    }
    minutes_by_user = {e.id: 0 for e in employees}
    durations = {s.id: _duration(s) for s in shifts}
    for sid, uid in assignments:
        minutes_by_user[uid] += durations[sid]

    return Result(
        "optimal" if status == cp_model.OPTIMAL else "feasible",
        sorted(assignments),
        unfilled,
        minutes_by_user,
    )


def week_bounds(any_day: date) -> tuple[date, date]:
    """Monday and Sunday of the week containing `any_day`."""
    from datetime import timedelta

    monday = any_day - timedelta(days=any_day.weekday())
    return monday, monday + timedelta(days=6)


def shift_minutes(start: time, end: time) -> int:
    return (datetime.combine(date.min, end) - datetime.combine(date.min, start)).seconds // 60
