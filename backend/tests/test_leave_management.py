from datetime import date

from sqlalchemy import select

from app.db.session import SessionLocal
from app.models import Employee, User
from app.models.leave import LeaveRequest
from app.services import leave_service

from .conftest import auth, login, make_user


def test_hr_edits_and_cancels_leave_with_reasons_and_balance_updates(client, monkeypatch):
    monkeypatch.setattr(leave_service, "portal_today", lambda: date(2026, 11, 30))
    headers = {}
    for role in ("employee", "manager", "hr"):
        email = f"leave-{role}@nemilink.com"
        make_user(email, role)
        headers[role] = auth(login(client, email).json())
    employee, manager, hr = (headers[role] for role in ("employee", "manager", "hr"))

    with SessionLocal() as db:
        owner = db.scalar(select(User).where(User.email == "leave-employee@nemilink.com"))
        db.add(Employee(
            user_id=owner.id, employee_code="LEAVE-01", name="Leave Tester",
            joining_date=date(2026, 1, 1), probation_end_date=date(2026, 3, 1),
        ))
        db.commit()

    api = "/api/v1/leaves"
    original = {"leave_type": "casual", "start_date": "2026-11-16", "end_date": "2026-11-20", "reason": "Family travel"}
    applied = client.post(api, headers=employee, json=original)
    assert applied.status_code == 201, applied.text
    request = api + f"/{applied.json()['id']}"
    update = {**original, "end_date": "2026-11-18", "reason": "Trip shortened"}

    def casual_balance():
        rows = client.get(api + "/balances", headers=employee).json()
        return next(row for row in rows if row["leave_type"] == "casual")

    for not_hr in (employee, manager):
        assert client.patch(request, headers=not_hr, json=update).status_code == 403
        assert client.post(request + "/cancel", headers=not_hr, json={"reason": "No travel"}).status_code == 403
    assert client.patch(request, headers=hr, json={**update, "reason": "   "}).status_code == 422
    assert client.post(request + "/cancel", headers=hr).status_code == 422

    pending_edit = client.patch(request, headers=hr, json={**original, "end_date": "2026-11-19", "reason": "Initial correction"})
    assert pending_edit.status_code == 200, pending_edit.text
    assert pending_edit.json()["status"] == "pending"
    assert casual_balance()["pending"] == 4
    assert client.post(request + "/approve", headers=hr, json={"comment": "Manager informed"}).status_code == 200
    assert casual_balance()["used"] == 4

    second = client.post(api, headers=employee, json={
        **original, "leave_type": "unpaid", "start_date": "2026-11-23", "end_date": "2026-11-23",
    })
    assert second.status_code == 201, second.text
    assert client.patch(request, headers=hr, json={
        **update, "end_date": "2026-11-23",
    }).status_code == 409
    assert client.patch(request, headers=hr, json={
        **update, "leave_type": "sick",
    }).status_code == 400

    edited = client.patch(request, headers=hr, json=update)
    assert edited.status_code == 200, edited.text
    result = edited.json()
    assert (result["status"], result["days"], result["reason"]) == ("approved", 3, "Family travel")
    assert result["review_comment"] == "Manager informed"
    assert (result["hr_changes"][0]["previous"]["days"], result["hr_changes"][0]["current"]["days"]) == (4, 3)
    assert casual_balance()["used"] == 3
    assert casual_balance()["available"] == 7

    cancelled = client.post(request + "/cancel", headers=hr, json={"reason": "  Employee did not travel  "})
    assert cancelled.status_code == 200, cancelled.text
    assert cancelled.json()["status"] == "cancelled"
    assert client.post(request + "/cancel", headers=hr, json={"reason": "Duplicate request"}).status_code == 409
    assert client.patch(request, headers=hr, json=update).status_code == 409
    assert (casual_balance()["used"], casual_balance()["available"]) == (0, 10)

    mine = client.get(api + "/my", headers=employee).json()
    saved = next(row for row in mine if row["id"] == applied.json()["id"])
    history = saved["hr_changes"]
    assert [item["action"] for item in history] == ["cancelled", "edited", "edited"]
    assert history[0]["reason"] == "Employee did not travel"
    assert history[0]["changed_by_email"] == "leave-hr@nemilink.com"
    assert history[0]["previous"]["status"] == "approved"
    assert history[0]["current"]["status"] == "cancelled"

    pending_url = api + f"/{second.json()['id']}/cancel"
    assert client.post(pending_url, headers=hr, json={"reason": "Schedule changed"}).status_code == 200


def test_backdated_leave_uses_available_balance_in_the_selected_year(client, monkeypatch):
    monkeypatch.setattr(leave_service, "portal_today", lambda: date(2026, 12, 4))
    email = "historical-leave@nemilink.com"
    make_user(email, "employee")
    headers = auth(login(client, email).json())
    with SessionLocal() as db:
        user = db.scalar(select(User).where(User.email == email))
        employee = Employee(
            user_id=user.id, employee_code="HIST-01", name="Historical Leave Test",
            joining_date=date(2026, 1, 22), probation_end_date=date(2026, 3, 22),
        )
        db.add(employee)
        db.flush()
        for leave_type, start, end, days, status in [
            ("casual", date(2026, 8, 24), date(2026, 8, 24), 1, "pending"),
            ("sick", date(2026, 8, 31), date(2026, 8, 31), 1, "pending"),
            ("sick", date(2026, 11, 13), date(2026, 11, 13), 1, "approved"),
            ("casual", date(2026, 12, 9), date(2026, 12, 11), 3, "approved"),
        ]:
            db.add(LeaveRequest(
                employee_id=employee.id, leave_type=leave_type, start_date=start, end_date=end,
                days=days, status=status, reason="Existing leave",
            ))
        db.commit()

    api = "/api/v1/leaves"
    request = {"leave_type": "casual", "start_date": "2026-06-11", "end_date": "2026-06-12", "reason": "Previously taken leave"}

    def available_casual_days():
        balances = client.get(api + "/balances", headers=headers).json()
        return next(balance["available"] for balance in balances if balance["leave_type"] == "casual")

    assert available_casual_days() == 6
    result = client.post(api, headers=headers, json=request)
    assert result.status_code == 201, result.text
    assert result.json()["days"] == 2
    assert result.json()["status"] == "pending"
    assert available_casual_days() == 4
    assert client.post(api, headers=headers, json=request).status_code == 409

    for changes, message in [
        ({"start_date": "2026-01-20", "end_date": "2026-01-21"}, "joining date"),
        ({"leave_type": "sick", "start_date": "2026-06-15", "end_date": "2026-06-15"}, "Available: 0"),
        ({"start_date": "2027-01-04", "end_date": "2027-01-05"}, "Available: 1"),
    ]:
        rejected = client.post(api, headers=headers, json={**request, **changes})
        assert rejected.status_code == 400, rejected.text
        assert message in rejected.json()["detail"]

    monkeypatch.setattr(leave_service, "portal_today", lambda: date(2027, 1, 4))
    previous_year = client.post(api, headers=headers, json={
        **request, "start_date": "2026-02-10", "end_date": "2026-02-11",
    })
    assert previous_year.status_code == 201, previous_year.text
    assert available_casual_days() == 1
