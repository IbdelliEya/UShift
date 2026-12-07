from .conftest import auth_header


def test_register_and_me(client, make_manager):
    token = make_manager()
    r = client.get("/api/auth/me", headers=auth_header(token))
    assert r.status_code == 200
    assert r.json()["role"] == "manager"
    assert "password_hash" not in r.json()


def test_weak_password_rejected(client):
    r = client.post(
        "/api/auth/register",
        json={"business_name": "Shop", "name": "Ali", "email": "a@b.tn", "password": "password"},
    )
    assert r.status_code == 422


def test_duplicate_email_rejected(client, make_manager):
    make_manager(email="same@x.tn")
    r = client.post(
        "/api/auth/register",
        json={"business_name": "Other", "name": "Bob", "email": "SAME@x.tn", "password": "Secret123"},
    )
    assert r.status_code == 409


def test_login_wrong_password_and_unknown_email_same_message(client, make_manager):
    make_manager(email="m@x.tn")
    wrong = client.post("/api/auth/login", json={"email": "m@x.tn", "password": "Nope12345"})
    unknown = client.post("/api/auth/login", json={"email": "ghost@x.tn", "password": "Nope12345"})
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json() == unknown.json()


def test_login_rate_limited(client, make_manager):
    make_manager(email="m@x.tn")
    codes = [
        client.post("/api/auth/login", json={"email": "m@x.tn", "password": "Wrong1234"}).status_code
        for _ in range(12)
    ]
    assert 429 in codes


def test_requests_without_or_with_bad_token_are_rejected(client):
    assert client.get("/api/team").status_code == 401
    assert client.get("/api/team", headers=auth_header("not-a-token")).status_code == 401


def test_security_headers_present(client):
    r = client.get("/api/health")
    assert r.headers["X-Content-Type-Options"] == "nosniff"
    assert r.headers["X-Frame-Options"] == "DENY"


def test_employee_cannot_do_manager_actions(client, make_manager, make_employee):
    boss = make_manager()
    _, emp = make_employee(boss, "e@x.tn")
    shift = {"title": "Morning", "date": "2027-02-01", "start_time": "08:00", "end_time": "12:00"}
    assert client.post("/api/shifts", headers=auth_header(emp), json=shift).status_code == 403
    assert client.post(
        "/api/team", headers=auth_header(emp),
        json={"name": "X", "email": "x@x.tn", "password": "Abc12345"},
    ).status_code == 403
    assert client.get("/api/timeclock/team", headers=auth_header(emp)).status_code == 403


def test_businesses_are_isolated(client, make_manager, make_employee):
    a = make_manager(email="a@a.tn", business="Shop A")
    b = make_manager(email="b@b.tn", business="Shop B")
    emp_a, _ = make_employee(a, "worker@a.tn")
    shift = client.post(
        "/api/shifts", headers=auth_header(a),
        json={"title": "Morning", "date": "2027-02-01", "start_time": "08:00", "end_time": "12:00"},
    ).json()

    # Business B sees nothing from A and cannot touch it.
    assert all(m["email"] != "worker@a.tn" for m in client.get("/api/team", headers=auth_header(b)).json())
    assert client.get("/api/shifts?week=2027-02-01", headers=auth_header(b)).json() == []
    assert client.delete(f"/api/shifts/{shift['id']}", headers=auth_header(b)).status_code == 404
    assert client.patch(f"/api/team/{emp_a}", headers=auth_header(b), json={"name": "Hacked"}).status_code == 404
    assert client.put(
        f"/api/shifts/{shift['id']}/assign", headers=auth_header(b), json={"user_ids": [emp_a]}
    ).status_code == 404

    # B cannot assign A's employee to its own shift either.
    shift_b = client.post(
        "/api/shifts", headers=auth_header(b),
        json={"title": "Evening", "date": "2027-02-01", "start_time": "16:00", "end_time": "20:00"},
    ).json()
    assert client.put(
        f"/api/shifts/{shift_b['id']}/assign", headers=auth_header(b), json={"user_ids": [emp_a]}
    ).status_code == 400
