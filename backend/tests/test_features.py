from .conftest import auth_header

MONDAY = "2027-02-01"  # a Monday


def add_shift(client, token, title, day, start, end, required=1):
    r = client.post(
        "/api/shifts",
        headers=auth_header(token),
        json={"title": title, "date": day, "start_time": start, "end_time": end, "required_staff": required},
    )
    assert r.status_code == 201, r.text
    return r.json()["id"]


def add_availability(client, token, weekday, start, end):
    r = client.post(
        "/api/availability/me",
        headers=auth_header(token),
        json={"weekday": weekday, "start_time": start, "end_time": end},
    )
    assert r.status_code == 201, r.text


def test_invalid_shift_times_rejected(client, make_manager):
    boss = make_manager()
    r = client.post(
        "/api/shifts", headers=auth_header(boss),
        json={"title": "Bad", "date": MONDAY, "start_time": "12:00", "end_time": "08:00"},
    )
    assert r.status_code == 422


def test_auto_schedule_respects_availability_overlap_and_hours(client, make_manager, make_employee):
    boss = make_manager()
    sara_id, sara = make_employee(boss, "sara@x.tn", "Sara", max_hours=8)
    omar_id, omar = make_employee(boss, "omar@x.tn", "Omar", max_hours=40)

    # Sara: Monday mornings only. Omar: all day Monday and Tuesday.
    add_availability(client, sara, 0, "08:00", "13:00")
    add_availability(client, omar, 0, "08:00", "22:00")
    add_availability(client, omar, 1, "08:00", "22:00")

    morning = add_shift(client, boss, "Morning", MONDAY, "08:00", "12:00", required=2)
    evening = add_shift(client, boss, "Evening", MONDAY, "16:00", "20:00")
    overlap = add_shift(client, boss, "Overlap", MONDAY, "10:00", "14:00")
    tuesday = add_shift(client, boss, "Tuesday", "2027-02-02", "08:00", "16:00")

    r = client.post("/api/schedule/generate", headers=auth_header(boss), json={"week_start": "2027-02-03"})
    assert r.status_code == 200, r.text
    plan = r.json()
    pairs = {(a["shift_id"], a["user_id"]) for a in plan["assignments"]}

    shift_hours = {morning: (0, "08:00", "12:00"), evening: (0, "16:00", "20:00"),
                   overlap: (0, "10:00", "14:00"), tuesday: (1, "08:00", "16:00")}

    # Every slot that can be filled is filled: 4 of the 5 slots.
    assert len(pairs) == 4
    # Sara only works inside her Monday 08:00-13:00 window, and never over 8 hours.
    for shift_id, user_id in pairs:
        if user_id == sara_id:
            day, start, end = shift_hours[shift_id]
            assert day == 0 and start >= "08:00" and end <= "13:00"
    assert plan["hours_by_user"][str(sara_id)] <= 8
    # Nobody works the overlapping morning and 10-14 shifts at the same time.
    for uid in (sara_id, omar_id):
        assert not ((morning, uid) in pairs and (overlap, uid) in pairs)
    assert (tuesday, omar_id) in pairs and (evening, omar_id) in pairs
    assert sum(plan["unfilled"].values()) == 1

    # Apply, then each employee only sees their own shifts.
    r = client.post(
        "/api/schedule/apply", headers=auth_header(boss),
        json={"week_start": MONDAY, "assignments": plan["assignments"]},
    )
    assert r.status_code == 204
    sara_shifts = client.get(f"/api/shifts?week={MONDAY}", headers=auth_header(sara)).json()
    expected = sorted(sid for sid, uid in pairs if uid == sara_id)
    assert sorted(s["id"] for s in sara_shifts) == expected


def test_apply_rejects_foreign_ids(client, make_manager, make_employee):
    a = make_manager(email="a@a.tn")
    b = make_manager(email="b@b.tn")
    emp_b, _ = make_employee(b, "w@b.tn")
    shift_a = add_shift(client, a, "Morning", MONDAY, "08:00", "12:00")
    r = client.post(
        "/api/schedule/apply", headers=auth_header(a),
        json={"week_start": MONDAY, "assignments": [{"shift_id": shift_a, "user_id": emp_b}]},
    )
    assert r.status_code == 400


def test_time_clock(client, make_manager, make_employee):
    boss = make_manager()
    emp_id, emp = make_employee(boss, "e@x.tn")
    assert client.post("/api/timeclock/clock-out", headers=auth_header(emp)).status_code == 400
    assert client.post("/api/timeclock/clock-in", headers=auth_header(emp)).status_code == 201
    assert client.post("/api/timeclock/clock-in", headers=auth_header(emp)).status_code == 400

    team = client.get("/api/timeclock/team", headers=auth_header(boss)).json()
    assert next(r for r in team if r["user_id"] == emp_id)["clocked_in"] is True

    assert client.post("/api/timeclock/clock-out", headers=auth_header(emp)).status_code == 200
    me = client.get("/api/timeclock/me", headers=auth_header(emp)).json()
    assert me["open_entry"] is None
    assert len(me["entries"]) == 1


def test_chat_websocket(client, make_manager, make_employee):
    boss = make_manager()
    _, emp = make_employee(boss, "e@x.tn", "Lina")
    other = make_manager(email="other@y.tn", business="Other")

    with client.websocket_connect("/ws/chat") as ws_boss, client.websocket_connect("/ws/chat") as ws_emp:
        ws_boss.send_json({"token": boss})
        assert ws_boss.receive_json()["type"] == "ready"
        ws_emp.send_json({"token": emp})
        assert ws_emp.receive_json()["type"] == "ready"

        ws_emp.send_json({"content": "Hello team!"})
        got = ws_boss.receive_json()
        assert got["message"]["content"] == "Hello team!"
        assert got["message"]["user_name"] == "Lina"
        assert ws_emp.receive_json()["message"]["content"] == "Hello team!"

    history = client.get("/api/chat/messages", headers=auth_header(boss)).json()
    assert [m["content"] for m in history] == ["Hello team!"]
    # Another business cannot read it.
    assert client.get("/api/chat/messages", headers=auth_header(other)).json() == []


def test_chat_rejects_bad_token(client):
    with client.websocket_connect("/ws/chat") as ws:
        ws.send_json({"token": "bad"})
        try:
            ws.receive_json()
            raised = False
        except Exception:
            raised = True
        assert raised
