from datetime import date, datetime, timedelta

from app.breaks import Slot, plan_breaks, to_time
from app.routers.today import local_now
from tests.conftest import auth_header


def _overlap(a, b):
    return a.start < b.end and b.start < a.end


def test_break_rules_by_shift_length():
    plans = plan_breaks([Slot(1, 1, 1, 8 * 60, 11 * 60), Slot(2, 2, 2, 8 * 60, 13 * 60),
                         Slot(3, 3, 3, 8 * 60, 15 * 60), Slot(4, 4, 4, 8 * 60, 17 * 60)])
    kinds = {a: [p.kind.value for p in plans if p.assignment_id == a] for a in (1, 2, 3, 4)}
    assert kinds == {1: [], 2: ["break"], 3: ["break", "lunch", "break"], 4: ["break", "lunch", "break"]}
    lunch = {p.assignment_id: p.end - p.start for p in plans if p.kind.value == "lunch"}
    assert lunch == {3: 30, 4: 60}


def test_breaks_are_staggered_and_inside_the_shift():
    slots = [Slot(i, 1, i, 8 * 60, 14 * 60) for i in range(1, 4)]
    plans = plan_breaks(slots)
    assert len(plans) == 9
    for p in plans:
        assert 8 * 60 + 45 <= p.start and p.end <= 14 * 60 - 45
    # the shift is never left with nobody on the floor
    for p in plans:
        others = [q for q in plans if q is not p and _overlap(p, q)]
        assert len({q.assignment_id for q in others} | {p.assignment_id}) < 3
    # one person's breaks never overlap and keep a gap of work in between
    for a in (1, 2, 3):
        mine = sorted((p for p in plans if p.assignment_id == a), key=lambda p: p.start)
        for x, y in zip(mine, mine[1:]):
            assert y.start >= x.end + 45


def _setup(client, make_manager, make_employee, day):
    boss = make_manager()
    _, sara = make_employee(boss, "sara@cafe.tn", name="Sara")
    _, omar = make_employee(boss, "omar@cafe.tn", name="Omar")
    shift = client.post("/api/shifts", headers=auth_header(boss), json={
        "title": "Morning", "date": day.isoformat(), "start_time": "08:00", "end_time": "15:00", "required_staff": 2,
    }).json()
    team = {m["name"]: m["id"] for m in client.get("/api/team", headers=auth_header(boss)).json()}
    return boss, sara, omar, shift, team


def test_assigning_plans_breaks_and_breaks_can_be_moved(client, make_manager, make_employee):
    boss, _, _, shift, team = _setup(client, make_manager, make_employee, date(2027, 1, 4))
    r = client.put(f"/api/shifts/{shift['id']}/assign", headers=auth_header(boss),
                   json={"user_ids": [team["Sara"], team["Omar"]]})
    assert r.status_code == 200
    people = r.json()["assigned"]
    assert all([b["kind"] for b in p["breaks"]] == ["break", "lunch", "break"] for p in people)
    lunches = [next(b for b in p["breaks"] if b["kind"] == "lunch") for p in people]
    assert lunches[0]["start_time"] != lunches[1]["start_time"]

    first = people[0]["breaks"][0]
    moved = client.patch(f"/api/breaks/{first['id']}", headers=auth_header(boss), json={"start_time": "09:00"})
    assert moved.status_code == 200 and moved.json()["end_time"] == "09:15:00"
    outside = client.patch(f"/api/breaks/{first['id']}", headers=auth_header(boss), json={"start_time": "07:00"})
    assert outside.status_code == 400


def test_cover_candidates_explain_who_can_take_a_shift(client, make_manager, make_employee):
    day = date(2027, 1, 4)  # a Monday
    boss, sara, omar, shift, team = _setup(client, make_manager, make_employee, day)
    client.post("/api/availability/me", headers=auth_header(sara),
                json={"weekday": 0, "start_time": "07:00", "end_time": "16:00"})
    r = client.get(f"/api/shifts/{shift['id']}/candidates", headers=auth_header(boss))
    rows = {c["name"]: c for c in r.json()}
    assert rows["Sara"]["eligible"] is True
    assert rows["Omar"]["eligible"] is False and rows["Omar"]["reason"] == "Not available at this time"
    assert r.json()[0]["name"] == "Sara"
    # employees cannot use it
    assert client.get(f"/api/shifts/{shift['id']}/candidates", headers=auth_header(sara)).status_code == 403


def test_break_clock_and_today_board(client, make_manager, make_employee):
    today = local_now().date()
    boss, sara, _, shift, team = _setup(client, make_manager, make_employee, today)
    # make the shift cover the whole day so the test works at any hour
    client.put(f"/api/shifts/{shift['id']}", headers=auth_header(boss), json={
        "title": "All day", "date": today.isoformat(), "start_time": "00:00", "end_time": "23:59", "required_staff": 2,
    })
    client.put(f"/api/shifts/{shift['id']}/assign", headers=auth_header(boss), json={"user_ids": [team["Sara"]]})

    assert client.post("/api/timeclock/break-start", headers=auth_header(sara)).status_code == 400
    assert client.post("/api/timeclock/clock-in", headers=auth_header(sara)).status_code == 201
    assert client.post("/api/timeclock/break-start", headers=auth_header(sara)).status_code == 200
    assert client.post("/api/timeclock/break-start", headers=auth_header(sara)).status_code == 400

    board = client.get("/api/today", headers=auth_header(boss)).json()
    row = next(r for r in board["rows"] if r["name"] == "Sara")
    assert row["status"] == "on_break" and row["on_break_since"]
    assert len(row["breaks"]) == 3

    assert client.post("/api/timeclock/break-end", headers=auth_header(sara)).status_code == 200
    board = client.get("/api/today", headers=auth_header(boss)).json()
    assert next(r for r in board["rows"] if r["name"] == "Sara")["status"] == "working"
    assert board["active_shifts"][0]["present"] == 1

    # an employee only sees their own row
    mine = client.get("/api/today", headers=auth_header(sara)).json()
    assert [r["name"] for r in mine["rows"]] == ["Sara"]

    out = client.post("/api/timeclock/clock-out", headers=auth_header(sara))
    assert out.status_code == 200
    assert client.get("/api/timeclock/me", headers=auth_header(sara)).json()["on_break_since"] is None
